# langchain-datafortok

This package contains the LangChain integration with [DataForTok](https://datafortok.com), the TikTok data API built for AI agents: public data only, no TikTok login, pay per result.

It gives a LangChain or LangGraph agent five tools for public TikTok data, built on the official [`datafortok`](https://pypi.org/project/datafortok/) Python client.

## Installation

```bash
pip install -U langchain-datafortok
```

Python 3.11+. Create an API key at [datafortok.com/signup](https://datafortok.com/signup) (400 free credits once you confirm your email address, no card needed) and set it:

```bash
export DATAFORTOK_API_KEY="sk_live_..."
```

A test key (`sk_test_...`, created under Dashboard → API keys) returns sample data in the live shape and costs nothing: use it while you build and in CI.

| Environment variable | Meaning |
|---|---|
| `DATAFORTOK_API_KEY` | Your API key (or pass `api_key=`) |
| `DATAFORTOK_BASE_URL` | Optional, default `https://api.datafortok.com` (or pass `base_url=`) |

## Tools

| Tool class | Tool name | What it returns |
|---|---|---|
| `DataForTokProfileTool` | `tiktok_profile` | Public profile of a TikTok user: name, bio, avatar and follower, like and video counts |
| `DataForTokVideoTool` | `tiktok_video` | One public TikTok video or photo post by URL: caption, author, play, like, comment, share and save counts, duration, cover and media URLs, sound, hashtags, mentions and location |
| `DataForTokCommentsTool` | `tiktok_comments` | Top-level comments on a public TikTok video, in TikTok's order |
| `DataForTokSearchTool` | `tiktok_search` | Public TikTok videos matching a keyword, in TikTok's search order |
| `DataForTokProfileVideosTool` | `tiktok_profile_videos` | A TikTok user's most recent public videos, pinned first, then newest first |

`DataForTokToolkit` returns all five with one key.

Each tool waits for its job (up to `timeout`, default 120 s) and answers with compact JSON for the model: `results`, `unavailable` (set when TikTok has no data for the item, e.g. a deleted or private video), `nextCursor` (pass it back as `cursor` for the next page) and `creditsCharged`. The whole job is attached as the tool message's `artifact`. API errors such as `insufficient_credits` come back to the agent as an error tool message with the API's error code.

## Use a tool directly

```python
from langchain_datafortok import DataForTokProfileTool, DataForTokVideoTool

profile = DataForTokProfileTool()
print(profile.invoke({"username": "tiktok"}))

video = DataForTokVideoTool()
video_url = "https://www.tiktok.com/@tiktok/video/..."  # any public video URL
print(video.invoke({"url": video_url}))
```

## Use within an agent

```python
from langchain.agents import create_agent
from langchain_datafortok import DataForTokToolkit

tools = DataForTokToolkit().get_tools()
agent = create_agent("openai:gpt-5", tools)

result = agent.invoke(
    {"messages": [("user", "How many followers does the TikTok account @tiktok have?")]}
)
print(result["messages"][-1].content)
```

## Cost

Every result costs 4 credits; a job that fails costs nothing. Packs and current prices: [datafortok.com/pricing](https://datafortok.com/pricing). Media URLs in results (avatars, covers, video files) expire after about 48 hours: download what you need to keep.

## Links

- API docs: https://datafortok.com/docs
- Python client: https://pypi.org/project/datafortok/
- Remote MCP server (alternative for MCP-capable agents): `https://api.datafortok.com/mcp`
- Support: info@datafortok.com

DataForTok is an independent service, not affiliated with TikTok or ByteDance.

MIT License. Copyright 2026 BSI OÜ.
