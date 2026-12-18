from __future__ import annotations

import json
from typing import Any

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_tests.unit_tests import ToolsUnitTests

from langchain_datafortok import (
    DataForTokCommentsTool,
    DataForTokProfileTool,
    DataForTokProfileVideosTool,
    DataForTokSearchTool,
    DataForTokToolkit,
    DataForTokVideoTool,
)
from langchain_datafortok.tools import DataForTokBaseTool
from tests.unit_tests.conftest import SAMPLE_PROFILE, FakeApi, make_job

KEY = "sk_test_unit"
VIDEO_URL = "https://www.tiktok.com/@sunny.bakes/video/7441852630172419361"


class _Base(ToolsUnitTests):
    @property
    def tool_constructor_params(self) -> dict[str, Any]:
        return {"api_key": KEY}

    @property
    def init_from_env_params(
        self,
    ) -> tuple[dict[str, str], dict[str, Any], dict[str, Any]]:
        return (
            {
                "DATAFORTOK_API_KEY": KEY,
                "DATAFORTOK_BASE_URL": "https://api.example.com",
            },
            {},
            {"api_key": KEY, "base_url": "https://api.example.com"},
        )


class TestProfileToolUnit(_Base):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return DataForTokProfileTool

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"username": "tiktok"}


class TestVideoToolUnit(_Base):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return DataForTokVideoTool

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"url": VIDEO_URL}


class TestCommentsToolUnit(_Base):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return DataForTokCommentsTool

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"url": VIDEO_URL, "limit": 10}


class TestSearchToolUnit(_Base):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return DataForTokSearchTool

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"keyword": "sourdough", "limit": 10}


class TestProfileVideosToolUnit(_Base):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return DataForTokProfileVideosTool

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"username": "tiktok", "limit": 10}


def _tool_call(tool: BaseTool, args: dict[str, Any]) -> dict[str, Any]:
    return {"args": args, "id": "call_1", "name": tool.name, "type": "tool_call"}


def test_missing_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATAFORTOK_API_KEY", raising=False)
    with pytest.raises(ValueError, match="DATAFORTOK_API_KEY"):
        DataForTokProfileTool()


def test_default_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATAFORTOK_BASE_URL", raising=False)
    assert DataForTokProfileTool(api_key=KEY).base_url == "https://api.datafortok.com"


def test_profile_request_and_output(fake_api: FakeApi) -> None:
    fake_api.reply(200, make_job([SAMPLE_PROFILE], creditsCharged=4))
    tool = DataForTokProfileTool(api_key=KEY)

    message = tool.invoke(_tool_call(tool, {"username": "tiktok"}))

    assert isinstance(message, ToolMessage)
    request = fake_api.requests[0]
    assert request.full_url.startswith("https://api.datafortok.com/v1/tiktok/profile?")
    assert "wait=true" in request.full_url
    assert request.get_header("Authorization") == f"Bearer {KEY}"
    assert fake_api.body() == {"username": "tiktok"}
    content = json.loads(str(message.content))
    assert content == {
        "results": [SAMPLE_PROFILE],
        "unavailable": None,
        "nextCursor": None,
        "creditsCharged": 4,
    }
    assert message.artifact["id"] == "job_test"


def test_video_unavailable_is_not_an_error(fake_api: FakeApi) -> None:
    unavailable = {"reason": "not_found", "message": "No such video"}
    fake_api.reply(200, make_job([], unavailable=unavailable, creditsCharged=4))
    tool = DataForTokVideoTool(api_key=KEY)

    content = json.loads(tool.invoke({"url": VIDEO_URL}))

    assert fake_api.requests[0].full_url.split("?")[0].endswith("/v1/tiktok/video")
    assert content["results"] == []
    assert content["unavailable"] == unavailable


def test_list_tools_send_only_set_fields(fake_api: FakeApi) -> None:
    tool = DataForTokProfileVideosTool(api_key=KEY)
    tool.invoke(
        {"username": "tiktok", "limit": 5, "publishedAfter": "2026-11-01T00:00:00Z"}
    )
    assert fake_api.body() == {
        "username": "tiktok",
        "limit": 5,
        "publishedAfter": "2026-11-01T00:00:00Z",
    }
    assert "/v1/tiktok/profile-videos?" in fake_api.requests[0].full_url

    DataForTokSearchTool(api_key=KEY).invoke({"keyword": "sourdough"})
    assert fake_api.body() == {"keyword": "sourdough", "limit": 20}

    DataForTokCommentsTool(api_key=KEY).invoke({"url": VIDEO_URL, "cursor": "abc"})
    assert fake_api.body() == {"url": VIDEO_URL, "limit": 20, "cursor": "abc"}


def test_limit_is_validated() -> None:
    tool = DataForTokSearchTool(api_key=KEY)
    with pytest.raises(ValueError, match="limit"):
        tool.invoke({"keyword": "x", "limit": 500})


def test_api_error_becomes_tool_message(fake_api: FakeApi) -> None:
    fake_api.reply(
        402,
        {"error": {"code": "insufficient_credits", "message": "Not enough credits."}},
    )
    tool = DataForTokProfileTool(api_key=KEY)

    message = tool.invoke(_tool_call(tool, {"username": "tiktok"}))

    assert message.status == "error"
    assert "insufficient_credits" in message.content
    assert "Not enough credits." in message.content


def test_failed_job_becomes_tool_message(fake_api: FakeApi) -> None:
    error = {"code": "upstream_error", "message": "TikTok did not answer"}
    fake_api.reply(200, make_job([], status="failed", error=error))
    tool = DataForTokVideoTool(api_key=KEY)

    message = tool.invoke(_tool_call(tool, {"url": VIDEO_URL}))

    assert message.status == "error"
    assert "upstream_error" in message.content


async def test_async_profile(fake_api: FakeApi) -> None:
    fake_api.reply(200, make_job([SAMPLE_PROFILE]))
    tool = DataForTokProfileTool(api_key=KEY)

    message = await tool.ainvoke(_tool_call(tool, {"username": "tiktok"}))

    assert json.loads(message.content)["results"][0]["username"] == "sunny.bakes"


def test_toolkit_shares_settings() -> None:
    toolkit = DataForTokToolkit(
        api_key=KEY, base_url="https://api.example.com", timeout=30
    )
    tools = toolkit.get_tools()
    assert [t.name for t in tools] == [
        "tiktok_profile",
        "tiktok_video",
        "tiktok_comments",
        "tiktok_search",
        "tiktok_profile_videos",
    ]
    for tool in tools:
        assert isinstance(tool, DataForTokBaseTool)
        assert tool.base_url == "https://api.example.com"
        assert tool.timeout == 30
