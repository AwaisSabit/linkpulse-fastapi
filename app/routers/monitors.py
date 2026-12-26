"""Monitor CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Monitor
from app.schemas import MonitorCreate, MonitorOut, MonitorUpdate
from app.security import require_api_key

router = APIRouter(prefix="/monitors", tags=["monitors"])


def get_monitor_or_404(session: Session, monitor_id: int) -> Monitor:
    monitor = session.get(Monitor, monitor_id)
    if monitor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Monitor not found"
        )
    return monitor


def _ensure_name_free(session: Session, name: str, exclude_id: int | None = None) -> None:
    stmt = select(Monitor).where(Monitor.name == name)
    existing = session.scalars(stmt).first()
    if existing is not None and existing.id != exclude_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A monitor named '{name}' already exists",
        )


@router.post(
    "",
    response_model=MonitorOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
)
def create_monitor(payload: MonitorCreate, session: Session = Depends(get_db)):
    _ensure_name_free(session, payload.name)
    monitor = Monitor(**payload.model_dump())
    session.add(monitor)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A monitor named '{payload.name}' already exists",
        )
    session.refresh(monitor)
    return monitor


@router.get("", response_model=list[MonitorOut])
def list_monitors(
    session: Session = Depends(get_db),
    enabled: bool | None = Query(default=None),
    tag: str | None = Query(default=None),
    q: str | None = Query(default=None, description="Search name or URL"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    stmt = select(Monitor).order_by(Monitor.name.asc())
    if enabled is not None:
        stmt = stmt.where(Monitor.enabled.is_(enabled))
    monitors = list(session.scalars(stmt))
    if tag is not None:
        wanted = tag.strip().lower()
        monitors = [m for m in monitors if wanted in (m.tags or [])]
    if q:
        needle = q.strip().lower()
        monitors = [
            m for m in monitors if needle in m.name.lower() or needle in m.url.lower()
        ]
    return monitors[offset : offset + limit]


@router.get("/{monitor_id}", response_model=MonitorOut)
def get_monitor(monitor_id: int, session: Session = Depends(get_db)):
    return get_monitor_or_404(session, monitor_id)


@router.patch(
    "/{monitor_id}",
    response_model=MonitorOut,
    dependencies=[Depends(require_api_key)],
)
def update_monitor(
    monitor_id: int, payload: MonitorUpdate, session: Session = Depends(get_db)
):
    monitor = get_monitor_or_404(session, monitor_id)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided",
        )
    if "name" in changes and changes["name"] is not None:
        _ensure_name_free(session, changes["name"], exclude_id=monitor.id)
    for field, value in changes.items():
        if value is not None:
            setattr(monitor, field, value)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A monitor with that name already exists",
        )
    session.refresh(monitor)
    return monitor


@router.delete(
    "/{monitor_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_api_key)],
)
def delete_monitor(monitor_id: int, session: Session = Depends(get_db)):
    monitor = get_monitor_or_404(session, monitor_id)
    session.delete(monitor)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
