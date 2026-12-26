"""Application settings read from environment variables.

Settings are intentionally small and explicit. There is no settings
framework magic: each value is read once when the app is created, which
also makes tests able to pass explicit overrides to ``create_app``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Runtime settings for one LinkPulse instance."""

    database_url: str = "sqlite:///./linkpulse.db"
    # When set, write endpoints require this value in the X-API-Key header.
    # When unset (the local demo default), writes are open. See README.
    api_key: str | None = None
    app_name: str = "LinkPulse"
    user_agent: str = "LinkPulse/1.0 (+uptime monitor)"

    @classmethod
    def from_env(cls) -> "Settings":
        api_key = os.environ.get("LINKPULSE_API_KEY") or None
        return cls(
            database_url=os.environ.get(
                "LINKPULSE_DATABASE_URL", "sqlite:///./linkpulse.db"
            ),
            api_key=api_key,
        )
