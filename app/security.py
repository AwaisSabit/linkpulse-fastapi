"""Optional API-key protection for write endpoints.

If LINKPULSE_API_KEY is set, writes require a matching X-API-Key header.
If it is not set, writes are open, which is convenient for a local demo
and clearly documented in the README. Reads are always open.
"""

from __future__ import annotations

import secrets

from fastapi import Header, HTTPException, Request, status


def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    expected = request.app.state.settings.api_key
    if not expected:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid X-API-Key header is required for this operation",
        )
