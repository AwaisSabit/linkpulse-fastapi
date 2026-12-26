"""Endpoints that run checks now."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Monitor
from app.routers.monitors import get_monitor_or_404
from app.schemas import CheckAllResult, CheckOut
from app.security import require_api_key
from app.services.recording import run_check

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
