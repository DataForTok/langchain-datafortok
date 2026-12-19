"""DataForTok tools for public TikTok profiles, videos, comments and search."""

from __future__ import annotations

import json
from typing import Any, ClassVar, Literal, Self

from datafortok import (
    AsyncDataForTok,
    DataForTok,
    DataForTokError,
    JobFailedError,
    JobTimeoutError,
)
from langchain_core.callbacks import (
    AsyncCallbackManagerForToolRun,
    CallbackManagerForToolRun,
)
from langchain_core.tools import BaseTool, ToolException
from langchain_core.utils import from_env, secret_from_env
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    SecretStr,
    model_validator,
)

DEFAULT_BASE_URL = "https://api.datafortok.com"
"""The DataForTok API. Override with `base_url` or `DATAFORTOK_BASE_URL`."""

DEFAULT_TIMEOUT = 120.0
"""Seconds a tool waits for its job before giving up."""

_USERNAME = (
    "TikTok username, or the profile's URL (https://www.tiktok.com/@name); "
    "case-insensitive, a leading @ is ignored."
)
_VIDEO_URL = (
    "The video: its URL (https://www.tiktok.com/@user/video/<id>), a short share link "
    "(https://vm.tiktok.com/<code>/, https://vt.tiktok.com/<code>/ or "
    "https://www.tiktok.com/t/<code>/), or its numeric id."
)
_LIMIT = (
    "The most results to return, 1 to 100 (default 20). Each result is charged, "
    "so this also caps the cost."
)
_CURSOR = (
    "The previous page's nextCursor, to get the next page. "
    "Leave it out for the first page."
)


class ProfileInput(BaseModel):
    """Input of `tiktok_profile`."""

    username: str = Field(description=_USERNAME)


class VideoInput(BaseModel):
    """Input of `tiktok_video`."""

    url: str = Field(description=_VIDEO_URL)


class CommentsInput(BaseModel):
    """Input of `tiktok_comments`."""

    url: str = Field(description=_VIDEO_URL)
    limit: int = Field(default=20, ge=1, le=100, description=_LIMIT)
    cursor: str | None = Field(default=None, description=_CURSOR)
    postedAfter: str | None = Field(
        default=None, description="Only comments posted after this time (ISO 8601)."
    )


class SearchInput(BaseModel):
    """Input of `tiktok_search`."""

    keyword: str = Field(
        min_length=1,
        max_length=100,
        description="What to search for, as typed into TikTok's search box.",
    )
    limit: int = Field(default=20, ge=1, le=100, description=_LIMIT)
    cursor: str | None = Field(default=None, description=_CURSOR)
    publishedAfter: str | None = Field(
        default=None, description="Only videos published after this time (ISO 8601)."
    )


class ProfileVideosInput(BaseModel):
    """Input of `tiktok_profile_videos`."""

    username: str = Field(description=_USERNAME)
    limit: int = Field(default=20, ge=1, le=100, description=_LIMIT)
    cursor: str | None = Field(default=None, description=_CURSOR)
    publishedAfter: str | None = Field(
        default=None, description="Only videos published after this time (ISO 8601)."
    )


ScraperName = Literal[
    "tiktok_profile",
    "tiktok_video",
    "tiktok_comments",
    "tiktok_search",
    "tiktok_profile_videos",
]


def summarize_job(job: dict[str, Any]) -> dict[str, Any]:
    """The part of a finished job an agent needs: results, why none, next page, cost."""
    return {
        "results": job.get("results") or [],
        "unavailable": job.get("unavailable"),
        "nextCursor": job.get("nextCursor"),
        "creditsCharged": job.get("creditsCharged"),
    }


def _to_tool_exception(error: Exception) -> ToolException:
    if isinstance(error, DataForTokError):
        return ToolException(f"DataForTok error {error.code}: {error.message}")
    if isinstance(error, JobFailedError):
        return ToolException(
            f"DataForTok job failed ({error.code}): {error}. Nothing was charged."
        )
    return ToolException(str(error))


class DataForTokBaseTool(BaseTool):
    """Shared settings and transport of the DataForTok tools.

    Returns `content_and_artifact`: the content is compact JSON for the model
    (`results`, `unavailable`, `nextCursor`, `creditsCharged`), the artifact is the
    whole job as the API returned it.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    api_key: SecretStr = Field(
        default_factory=secret_from_env("DATAFORTOK_API_KEY", default=""),
    )
    """DataForTok API key (`sk_live_…`, or a free `sk_test_…` sandbox key). Read from
    `DATAFORTOK_API_KEY` when not passed."""
    base_url: str = Field(
        default_factory=from_env("DATAFORTOK_BASE_URL", default=DEFAULT_BASE_URL),
    )
    """API base URL. Read from `DATAFORTOK_BASE_URL`, default `https://api.datafortok.com`."""
    timeout: float = DEFAULT_TIMEOUT
    """Seconds to wait for the job before the tool gives up."""

    response_format: Literal["content", "content_and_artifact"] = "content_and_artifact"
    handle_tool_error: bool | str | Any = True

    scraper: ClassVar[ScraperName]

    _client: DataForTok = PrivateAttr()
    _async_client: AsyncDataForTok = PrivateAttr()

    @model_validator(mode="after")
    def _create_clients(self) -> Self:
        key = self.api_key.get_secret_value()
        if not key:
            msg = "Pass api_key or set the DATAFORTOK_API_KEY environment variable."
            raise ValueError(msg)
        self._client = DataForTok(key, base_url=self.base_url)
        self._async_client = AsyncDataForTok(key, base_url=self.base_url)
        return self

    @staticmethod
    def _payload(**kwargs: Any) -> dict[str, Any]:
        return {name: value for name, value in kwargs.items() if value is not None}

    def _call(self, payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        try:
            job = self._client.run(self.scraper, payload, timeout=self.timeout)
        except (DataForTokError, JobFailedError, JobTimeoutError) as error:
            raise _to_tool_exception(error) from error
        return json.dumps(summarize_job(job), ensure_ascii=False), job

    async def _acall(self, payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        try:
            job = await self._async_client.run(
                self.scraper, payload, timeout=self.timeout
            )
        except (DataForTokError, JobFailedError, JobTimeoutError) as error:
            raise _to_tool_exception(error) from error
        return json.dumps(summarize_job(job), ensure_ascii=False), job


class DataForTokProfileTool(DataForTokBaseTool):
    """Public profile of a TikTok user.

    Setup:
        Install `langchain-datafortok` and set `DATAFORTOK_API_KEY`
        (get a key at https://datafortok.com/signup).

        ```bash
        pip install -U langchain-datafortok
        export DATAFORTOK_API_KEY="sk_live_..."
        ```

    Instantiation:
        ```python
        from langchain_datafortok import DataForTokProfileTool

        tool = DataForTokProfileTool()
        ```

    Invocation with args:
        ```python
        tool.invoke({"username": "tiktok"})
        ```

    Invocation with ToolCall:
        ```python
        tool.invoke(
            {
                "args": {"username": "tiktok"},
                "id": "1",
                "name": tool.name,
                "type": "tool_call",
            }
        )
        ```
    """

    name: str = "tiktok_profile"
    description: str = (
        "Public profile of a TikTok user: name, bio, avatar and follower, like and "
        "video counts."
    )
    args_schema: type[BaseModel] = ProfileInput
    scraper: ClassVar[ScraperName] = "tiktok_profile"

    def _run(
        self,
        username: str,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch the profile."""
        return self._call(self._payload(username=username))

    async def _arun(
        self,
        username: str,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch the profile."""
        return await self._acall(self._payload(username=username))


class DataForTokVideoTool(DataForTokBaseTool):
    """One public TikTok video or photo post by URL.

    Setup:
        Install `langchain-datafortok` and set `DATAFORTOK_API_KEY`.

    Instantiation:
        ```python
        from langchain_datafortok import DataForTokVideoTool

        tool = DataForTokVideoTool()
        ```

    Invocation with args:
        ```python
        tool.invoke({"url": "https://www.tiktok.com/@user/video/1234567890123456789"})
        ```
    """

    name: str = "tiktok_video"
    description: str = (
        "One public TikTok video or photo post by URL: caption, author, play, like, "
        "comment, share and save counts, duration, cover and media URLs, sound, "
        "hashtags, mentions and location."
    )
    args_schema: type[BaseModel] = VideoInput
    scraper: ClassVar[ScraperName] = "tiktok_video"

    def _run(
        self,
        url: str,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch the video."""
        return self._call(self._payload(url=url))

    async def _arun(
        self,
        url: str,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch the video."""
        return await self._acall(self._payload(url=url))


class DataForTokCommentsTool(DataForTokBaseTool):
    """Top-level comments on a public TikTok video.

    Setup:
        Install `langchain-datafortok` and set `DATAFORTOK_API_KEY`.

    Instantiation:
        ```python
        from langchain_datafortok import DataForTokCommentsTool

        tool = DataForTokCommentsTool()
        ```
    """

    name: str = "tiktok_comments"
    description: str = (
        "Top-level comments on a public TikTok video, in TikTok's order: text, author, "
        "likes, reply count and whether the creator liked it."
    )
    args_schema: type[BaseModel] = CommentsInput
    scraper: ClassVar[ScraperName] = "tiktok_comments"

    def _run(
        self,
        url: str,
        limit: int = 20,
        cursor: str | None = None,
        postedAfter: str | None = None,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch one page of comments."""
        return self._call(
            self._payload(url=url, limit=limit, cursor=cursor, postedAfter=postedAfter)
        )

    async def _arun(
        self,
        url: str,
        limit: int = 20,
        cursor: str | None = None,
        postedAfter: str | None = None,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch one page of comments."""
        return await self._acall(
            self._payload(url=url, limit=limit, cursor=cursor, postedAfter=postedAfter)
        )


class DataForTokSearchTool(DataForTokBaseTool):
    """Public TikTok videos matching a keyword.

    Setup:
        Install `langchain-datafortok` and set `DATAFORTOK_API_KEY`.

    Instantiation:
        ```python
        from langchain_datafortok import DataForTokSearchTool

        tool = DataForTokSearchTool()
        ```
    """

    name: str = "tiktok_search"
    description: str = (
        "Public TikTok videos matching a keyword, in TikTok's search order, each with "
        "the same fields as a video detail."
    )
    args_schema: type[BaseModel] = SearchInput
    scraper: ClassVar[ScraperName] = "tiktok_search"

    def _run(
        self,
        keyword: str,
        limit: int = 20,
        cursor: str | None = None,
        publishedAfter: str | None = None,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch one page of search results."""
        return self._call(
            self._payload(
                keyword=keyword,
                limit=limit,
                cursor=cursor,
                publishedAfter=publishedAfter,
            )
        )

    async def _arun(
        self,
        keyword: str,
        limit: int = 20,
        cursor: str | None = None,
        publishedAfter: str | None = None,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch one page of search results."""
        return await self._acall(
            self._payload(
                keyword=keyword,
                limit=limit,
                cursor=cursor,
                publishedAfter=publishedAfter,
            )
        )


class DataForTokProfileVideosTool(DataForTokBaseTool):
    """A TikTok user's public videos, newest first.

    Setup:
        Install `langchain-datafortok` and set `DATAFORTOK_API_KEY`.

    Instantiation:
        ```python
        from langchain_datafortok import DataForTokProfileVideosTool

        tool = DataForTokProfileVideosTool()
        ```
    """

    name: str = "tiktok_profile_videos"
    description: str = (
        "A TikTok user's public videos, newest first, each with the same fields as a "
        "video detail; pinned videos are marked where they fall in that order."
    )
    args_schema: type[BaseModel] = ProfileVideosInput
    scraper: ClassVar[ScraperName] = "tiktok_profile_videos"

    def _run(
        self,
        username: str,
        limit: int = 20,
        cursor: str | None = None,
        publishedAfter: str | None = None,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch one page of the profile's videos."""
        return self._call(
            self._payload(
                username=username,
                limit=limit,
                cursor=cursor,
                publishedAfter=publishedAfter,
            )
        )

    async def _arun(
        self,
        username: str,
        limit: int = 20,
        cursor: str | None = None,
        publishedAfter: str | None = None,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Fetch one page of the profile's videos."""
        return await self._acall(
            self._payload(
                username=username,
                limit=limit,
                cursor=cursor,
                publishedAfter=publishedAfter,
            )
        )
