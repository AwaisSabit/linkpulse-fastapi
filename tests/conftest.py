"""Shared test fixtures.

Every check in the suite goes through httpx.MockTransport, so tests
never touch the real network. The ``fake_http`` fixture lets a test
change the status code or failure mode between checks.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class FakeHTTP:
    """Mutable fake HTTP behaviour for MockTransport."""

    def __init__(self) -> None:
        self.status_code = 200
        self.exception: Exception | None = None
        # Optional per-host overrides, e.g. {"down.example.com": 503}.
        self.by_host: dict[str, int] = {}
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.exception is not None:
            raise self.exception
        code = self.by_host.get(request.url.host, self.status_code)
        return httpx.Response(code, text="fake response", request=request)


@pytest.fixture()
def fake_http() -> FakeHTTP:
    return FakeHTTP()


def build_client(tmp_path, fake_http: FakeHTTP, api_key: str | None = None) -> TestClient:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path}/test.db",
        api_key=api_key,
    )
    app = create_app(
        settings=settings,
        transport=httpx.MockTransport(fake_http.handler),
    )
    return TestClient(app)


@pytest.fixture()
def client(tmp_path, fake_http) -> TestClient:
    return build_client(tmp_path, fake_http)


@pytest.fixture()
def auth_client(tmp_path, fake_http) -> TestClient:
    return build_client(tmp_path, fake_http, api_key="test-secret-key")


@pytest.fixture()
def make_monitor(client):
    """Create a monitor through the API and return its JSON body."""
    counter = {"n": 0}

    def _make(**overrides):
        counter["n"] += 1
        payload = {
            "name": f"Monitor {counter['n']}",
            "url": "https://example.com/",
        }
        payload.update(overrides)
        response = client.post("/monitors", json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    return _make
