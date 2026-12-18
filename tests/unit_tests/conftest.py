"""A fake DataForTok API in place of the client's `urlopen`: nothing leaves the test."""

from __future__ import annotations

import io
import json
from email.message import Message
from typing import Any, Self
from urllib.error import HTTPError
from urllib.request import Request

import pytest

# Sample profile from DataForTok's keyless sandbox (made-up account in the real
# shape, not from TikTok), fetched 2026-12-18.
SAMPLE_PROFILE = {
    "username": "sunny.bakes",
    "nickname": "Sunny Bakes official",
    "followers": 8713342,
    "following": 423,
    "likes": 198564529,
    "videos": 57,
    "verified": True,
    "avatarUrl": "https://example.com/avatars/tiktok/sunny.bakes.jpg",
    "bio": "",
    "id": "9601286856322640742",
    "private": False,
}


def make_job(results: list[Any], **overrides: Any) -> dict[str, Any]:
    job: dict[str, Any] = {
        "id": "job_test",
        "statusUrl": "https://api.datafortok.com/v1/jobs/job_test",
        "scraper": "tiktok.profile",
        "status": "succeeded",
        "mode": "test",
        "input": {},
        "error": None,
        "unavailable": None,
        "resultCount": len(results),
        "creditsCharged": 0,
        "createdAt": "2026-12-18T10:00:00.000Z",
        "startedAt": "2026-12-18T10:00:00.100Z",
        "finishedAt": "2026-12-18T10:00:01.000Z",
        "cache": {"hit": False, "scrapedAt": None},
        "resultsExpireAt": "2027-01-17T10:00:00.000Z",
        "results": results,
        "nextCursor": None,
    }
    job.update(overrides)
    return job


class FakeResponse:
    def __init__(self, status: int, body: dict[str, Any]) -> None:
        self.status = status
        self._body = json.dumps(body).encode()

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        return None


class FakeApi:
    """Answers each request with the next queued reply and records the requests."""

    def __init__(self) -> None:
        self.requests: list[Request] = []
        self.replies: list[tuple[int, dict[str, Any]]] = []

    def reply(self, status: int, body: dict[str, Any]) -> None:
        self.replies.append((status, body))

    def urlopen(self, request: Request, timeout: float | None = None) -> FakeResponse:
        self.requests.append(request)
        status, body = self.replies.pop(0) if self.replies else (200, make_job([]))
        if status >= 400:
            raise HTTPError(
                request.full_url,
                status,
                "error",
                Message(),
                io.BytesIO(json.dumps(body).encode()),
            )
        return FakeResponse(status, body)

    def body(self, index: int = -1) -> dict[str, Any]:
        data = self.requests[index].data
        assert isinstance(data, bytes)
        return json.loads(data)


@pytest.fixture
def fake_api(monkeypatch: pytest.MonkeyPatch) -> FakeApi:
    api = FakeApi()
    monkeypatch.setattr("datafortok._client.urlopen", api.urlopen)
    return api
