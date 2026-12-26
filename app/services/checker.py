"""Perform one HTTP check against a monitor.

The transport is injectable so tests can use httpx.MockTransport and
never touch the real network. In production the transport is None and
httpx makes a real request.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from app.models import Monitor

_DNS_HINTS = ("getaddrinfo", "nodename", "name or service not known", "temporary failure in name resolution")


@dataclass
class CheckOutcome:
    status: str  # "up" or "down"
    http_status_code: int | None
    response_time_ms: float | None
    error_type: str | None
    error_message: str | None


def classify_error(exc: Exception) -> tuple[str, str]:
    """Map an httpx exception to a simple (error_type, message) pair."""
    message = str(exc) or exc.__class__.__name__
    if isinstance(exc, httpx.TimeoutException):
        return "timeout", f"Request timed out: {message}"
    if isinstance(exc, httpx.ConnectError):
        lowered = message.lower()
        if any(hint in lowered for hint in _DNS_HINTS):
            return "dns", f"DNS lookup failed: {message}"
        return "connection", f"Connection failed: {message}"
    if isinstance(exc, httpx.InvalidURL):
        return "network", f"Invalid URL or proxy configuration: {message}"
    if isinstance(exc, httpx.HTTPError):
        return "network", f"Network error: {message}"
    return "network", f"Unexpected error: {message}"


def perform_check(
    monitor: Monitor,
    transport: httpx.BaseTransport | None = None,
    user_agent: str = "LinkPulse/1.0 (+uptime monitor)",
) -> CheckOutcome:
    """Request the monitor URL once and classify the outcome."""
    started = time.perf_counter()
    try:
        with httpx.Client(
            transport=transport,
            timeout=httpx.Timeout(monitor.timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": user_agent},
        ) as client:
            response = client.request(monitor.method, monitor.url)
    except Exception as exc:  # httpx errors are classified, not raised
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        error_type, message = classify_error(exc)
        return CheckOutcome(
            status="down",
            http_status_code=None,
            response_time_ms=elapsed_ms,
            error_type=error_type,
            error_message=message,
        )

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    expected = list(monitor.expected_status_codes or [200])
    if response.status_code in expected:
        return CheckOutcome(
            status="up",
            http_status_code=response.status_code,
            response_time_ms=elapsed_ms,
            error_type=None,
            error_message=None,
        )
    return CheckOutcome(
        status="down",
        http_status_code=response.status_code,
        response_time_ms=elapsed_ms,
        error_type="unexpected_status",
        error_message=(
            f"Expected status {expected}, got {response.status_code}"
        ),
    )
