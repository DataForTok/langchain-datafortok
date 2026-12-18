"""LangChain integration for DataForTok, the TikTok data API built for AI agents."""

from importlib import metadata

from langchain_datafortok.toolkits import DataForTokToolkit
from langchain_datafortok.tools import (
    DataForTokCommentsTool,
    DataForTokProfileTool,
    DataForTokProfileVideosTool,
    DataForTokSearchTool,
    DataForTokVideoTool,
)

try:
    __version__ = metadata.version(__package__ or __name__)
except metadata.PackageNotFoundError:
    __version__ = ""
del metadata

__all__ = [
    "DataForTokCommentsTool",
    "DataForTokProfileTool",
    "DataForTokProfileVideosTool",
    "DataForTokSearchTool",
    "DataForTokToolkit",
    "DataForTokVideoTool",
    "__version__",
]
