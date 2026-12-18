"""DataForTok toolkit: all five TikTok tools with one API key."""

from __future__ import annotations

from langchain_core.tools import BaseTool, BaseToolkit
from langchain_core.utils import from_env, secret_from_env
from pydantic import Field, SecretStr

from langchain_datafortok.tools import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    DataForTokCommentsTool,
    DataForTokProfileTool,
    DataForTokProfileVideosTool,
    DataForTokSearchTool,
    DataForTokVideoTool,
)


class DataForTokToolkit(BaseToolkit):
    """DataForTok toolkit: public TikTok data for agents.

    Setup:
        Install `langchain-datafortok` and set `DATAFORTOK_API_KEY`
        (get a key at https://datafortok.com/signup).

        ```bash
        pip install -U langchain-datafortok
        export DATAFORTOK_API_KEY="sk_live_..."
        ```

    Key init args:
        api_key: SecretStr
            DataForTok API key. Read from `DATAFORTOK_API_KEY` when not passed.
        base_url: str
            API base URL. Default `https://api.datafortok.com`.
        timeout: float
            Seconds each tool waits for its job. Default 120.

    Instantiate:
        ```python
        from langchain_datafortok import DataForTokToolkit

        toolkit = DataForTokToolkit()
        ```

    Tools:
        ```python
        toolkit.get_tools()
        ```

        ```txt
        tiktok_profile, tiktok_video, tiktok_comments, tiktok_search,
        tiktok_profile_videos
        ```

    Use within an agent:
        ```python
        from langchain.agents import create_agent

        agent = create_agent("openai:gpt-5", toolkit.get_tools())
        agent.invoke({"messages": [("user", "How many followers does @tiktok have?")]})
        ```
    """

    api_key: SecretStr = Field(
        default_factory=secret_from_env("DATAFORTOK_API_KEY", default=""),
    )
    base_url: str = Field(
        default_factory=from_env("DATAFORTOK_BASE_URL", default=DEFAULT_BASE_URL),
    )
    timeout: float = DEFAULT_TIMEOUT

    def get_tools(self) -> list[BaseTool]:
        """The five DataForTok tools, sharing this toolkit's key and settings."""
        settings = {
            "api_key": self.api_key,
            "base_url": self.base_url,
            "timeout": self.timeout,
        }
        return [
            DataForTokProfileTool(**settings),
            DataForTokVideoTool(**settings),
            DataForTokCommentsTool(**settings),
            DataForTokSearchTool(**settings),
            DataForTokProfileVideosTool(**settings),
        ]
