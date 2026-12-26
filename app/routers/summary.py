"""Overall status summary and per-monitor statistics."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.monitors import get_monitor_or_404
from app.schemas import MonitorStats, StatusSummary
from app.services.stats import WINDOWS, monitor_stats, status_summary

router = APIRouter(tags=["status"])


@router.get("/status", response_model=StatusSummary)
@router.get("/summary", response_model=StatusSummary)
def get_status(session: Session = Depends(get_db)):
    """Counts of up, down, and never-checked monitors, plus overall state."""
    return status_summary(session)


@router.get("/monitors/{monitor_id}/stats", response_model=MonitorStats)
def get_monitor_stats(
    monitor_id: int,
    session: Session = Depends(get_db),
    window: str = Query(default="24h", description="One of 24h, 7d, 30d, all"),
):
    """Uptime percentage and response-time stats over a time window."""
    monitor = get_monitor_or_404(session, monitor_id)
    if window not in WINDOWS:
        raise HTTPException(
            status_code=422,
            detail=f"window must be one of {sorted(WINDOWS)}",
        )
    return monitor_stats(session, monitor, window=window)
