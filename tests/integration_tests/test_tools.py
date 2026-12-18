"""Integration tests against the real API.

Run with a free sandbox key, which returns sample data and costs nothing:

    DATAFORTOK_API_KEY=sk_test_... make integration_tests
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool
from langchain_tests.integration_tests import ToolsIntegrationTests

from langchain_datafortok import DataForTokProfileTool, DataForTokVideoTool


class TestProfileToolIntegration(ToolsIntegrationTests):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return DataForTokProfileTool

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"username": "tiktok"}


class TestVideoToolIntegration(ToolsIntegrationTests):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return DataForTokVideoTool

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"url": "https://www.tiktok.com/@sunny.bakes/video/7441852630172419361"}
