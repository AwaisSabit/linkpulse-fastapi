"""Incident listing endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Incident
from app.routers.monitors import get_monitor_or_404
from app.schemas import IncidentOut

router = APIRouter(tags=["incidents"])


def _list_incidents(
    session: Session,
    state: str,
    monitor_id: int | None,
    limit: int,
    offset: int,
) -> list[Incident]:
    if state not in {"open", "closed", "all"}:
        raise HTTPException(
            status_code=422, detail="state must be 'open', 'closed', or 'all'"
        )
    stmt = select(Incident).order_by(
        Incident.started_at.desc(), Incident.id.desc()
    )
    if monitor_id is not None:
        stmt = stmt.where(Incident.monitor_id == monitor_id)
    if state == "open":
        stmt = stmt.where(Incident.ended_at.is_(None))
    elif state == "closed":
        stmt = stmt.where(Incident.ended_at.is_not(None))
    rows = list(session.scalars(stmt))
    return rows[offset : offset + limit]


@router.get("/incidents", response_model=list[IncidentOut])
def list_incidents(
    session: Session = Depends(get_db),
    state: str = Query(default="all"),
    monitor_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """List incidents across all monitors, newest first."""
    if monitor_id is not None:
        get_monitor_or_404(session, monitor_id)
    return _list_incidents(session, state, monitor_id, limit, offset)


@router.get("/monitors/{monitor_id}/incidents", response_model=list[IncidentOut])
def list_monitor_incidents(
    monitor_id: int,
    session: Session = Depends(get_db),
    state: str = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """List incidents for one monitor, newest first."""
    get_monitor_or_404(session, monitor_id)
    return _list_incidents(session, state, monitor_id, limit, offset)
