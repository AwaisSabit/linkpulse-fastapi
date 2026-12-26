"""Pydantic request and response schemas."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _validate_url(value: str) -> str:
    value = value.strip()
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("URL must start with http:// or https://")
    if not parsed.netloc or not parsed.hostname:
        raise ValueError("URL must include a host")
    if parsed.username or parsed.password:
        raise ValueError("URL must not contain credentials")
    return value


def _validate_name(value: str) -> str:
    value = " ".join(value.strip().split())
    if not value:
        raise ValueError("Name must not be empty")
    return value


def _validate_codes(value: list[int]) -> list[int]:
    if not value:
        raise ValueError("At least one expected status code is required")
    for code in value:
        if not 100 <= code <= 599:
            raise ValueError("Expected status codes must be between 100 and 599")
    # Keep order, drop duplicates.
    return list(dict.fromkeys(value))


def _validate_tags(value: list[str]) -> list[str]:
    cleaned: list[str] = []
    for tag in value:
        tag = tag.strip().lower()
        if not tag:
            raise ValueError("Tags must not be empty")
        if len(tag) > 40:
            raise ValueError("Tags must be at most 40 characters")
        if tag not in cleaned:
            cleaned.append(tag)
    if len(cleaned) > 20:
        raise ValueError("At most 20 tags are allowed")
    return cleaned


class MonitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=1, max_length=2048)
    method: str = "GET"
    expected_status_codes: list[int] = Field(default_factory=lambda: [200])
    interval_seconds: int = Field(default=300, ge=10, le=86400)
    timeout_seconds: float = Field(default=10.0, ge=1, le=60)
    enabled: bool = True
    tags: list[str] = Field(default_factory=list)

    _name = field_validator("name")(_validate_name)
    _url = field_validator("url")(_validate_url)
    _codes = field_validator("expected_status_codes")(_validate_codes)
    _tags = field_validator("tags")(_validate_tags)

    @field_validator("method")
    @classmethod
    def _method(cls, value: str) -> str:
        value = value.strip().upper()
        if value not in {"GET", "HEAD"}:
            raise ValueError("Method must be GET or HEAD")
        return value


class MonitorUpdate(BaseModel):
    """Partial update; every field is optional."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    url: str | None = Field(default=None, min_length=1, max_length=2048)
    method: str | None = None
    expected_status_codes: list[int] | None = None
    interval_seconds: int | None = Field(default=None, ge=10, le=86400)
    timeout_seconds: float | None = Field(default=None, ge=1, le=60)
    enabled: bool | None = None
    tags: list[str] | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return None if value is None else _validate_name(value)

    @field_validator("url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        return None if value is None else _validate_url(value)

    @field_validator("method")
    @classmethod
    def _method(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if value not in {"GET", "HEAD"}:
            raise ValueError("Method must be GET or HEAD")
        return value

    @field_validator("expected_status_codes")
    @classmethod
    def _codes(cls, value: list[int] | None) -> list[int] | None:
        return None if value is None else _validate_codes(value)

    @field_validator("tags")
    @classmethod
    def _tags(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _validate_tags(value)


class MonitorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str
    method: str
    expected_status_codes: list[int]
    interval_seconds: int
    timeout_seconds: float
    enabled: bool
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class CheckOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    monitor_id: int
    checked_at: datetime
    status: str
    http_status_code: int | None
    response_time_ms: float | None
    error_type: str | None
    error_message: str | None


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    monitor_id: int
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: float | None
    reason: str | None
    is_open: bool


class MonitorStats(BaseModel):
    monitor_id: int
    window: str
    current_status: str  # up, down, or unknown (never checked)
    total_checks: int
    up_checks: int
    down_checks: int
    uptime_percentage: float | None
    average_response_time_ms: float | None
    last_checked_at: datetime | None
    consecutive_failures: int


class StatusSummary(BaseModel):
    total_monitors: int
    enabled_monitors: int
    up: int
    down: int
    unknown: int
    open_incidents: int
    overall: str  # operational, degraded, down, or unknown


class CheckAllResult(BaseModel):
    checked: int
    up: int
    down: int
    results: list[CheckOut]
