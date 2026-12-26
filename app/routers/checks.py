"""Endpoints that run checks now."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CheckResult, Monitor
from app.routers.monitors import get_monitor_or_404
from app.schemas import CheckAllResult, CheckOut
from app.security import require_api_key
from app.services.recording import run_check
from app.services.stats import latest_check as find_latest_check

router = APIRouter(prefix="/monitors", tags=["checks"])


@router.post(
    "/check-all",
    response_model=CheckAllResult,
    dependencies=[Depends(require_api_key)],
)
def check_all(request: Request, session: Session = Depends(get_db)):
    """Check every enabled monitor once, in name order.

    This is the endpoint to call from cron or a scheduler of your own;
    LinkPulse does not run checks in the background by itself.
    """
    stmt = (
        select(Monitor)
        .where(Monitor.enabled.is_(True))
        .order_by(Monitor.name.asc())
    )
    monitors = list(session.scalars(stmt))
    results = [
        run_check(
            session,
            monitor,
            transport=request.app.state.http_transport,
            user_agent=request.app.state.settings.user_agent,
        )
        for monitor in monitors
    ]
    return CheckAllResult(
        checked=len(results),
        up=sum(1 for r in results if r.status == "up"),
        down=sum(1 for r in results if r.status == "down"),
        results=[CheckOut.model_validate(r) for r in results],
    )


@router.post(
    "/{monitor_id}/check",
    response_model=CheckOut,
    dependencies=[Depends(require_api_key)],
)
def check_one(monitor_id: int, request: Request, session: Session = Depends(get_db)):
    """Run one check now, even if the monitor is disabled.

    Checking a disabled monitor manually is allowed on purpose: it is how
    you verify a fix before re-enabling scheduled checks.
    """
    monitor = get_monitor_or_404(session, monitor_id)
    return run_check(
        session,
        monitor,
        transport=request.app.state.http_transport,
        user_agent=request.app.state.settings.user_agent,
    )


@router.get("/{monitor_id}/checks", response_model=list[CheckOut])
def list_checks(
    monitor_id: int,
    session: Session = Depends(get_db),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """List check history for one monitor, newest first."""
    get_monitor_or_404(session, monitor_id)
    if status_filter is not None and status_filter not in {"up", "down"}:
        raise HTTPException(status_code=422, detail="status must be 'up' or 'down'")
    stmt = (
        select(CheckResult)
        .where(CheckResult.monitor_id == monitor_id)
        .order_by(CheckResult.checked_at.desc(), CheckResult.id.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(CheckResult.status == status_filter)
    rows = list(session.scalars(stmt))
    return rows[offset : offset + limit]


@router.get("/{monitor_id}/checks/latest", response_model=CheckOut)
def latest_check(monitor_id: int, session: Session = Depends(get_db)):
    """Return the most recent check, or 404 if never checked."""
    get_monitor_or_404(session, monitor_id)
    check = find_latest_check(session, monitor_id)
    if check is None:
        raise HTTPException(status_code=404, detail="Monitor has not been checked yet")
    return check
