"""Uptime and status calculations from recorded checks."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CheckResult, Incident, Monitor
from app.schemas import MonitorStats, StatusSummary

WINDOWS: dict[str, timedelta | None] = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "all": None,
}


def latest_check(session: Session, monitor_id: int) -> CheckResult | None:
    stmt = (
        select(CheckResult)
        .where(CheckResult.monitor_id == monitor_id)
        .order_by(CheckResult.checked_at.desc(), CheckResult.id.desc())
        .limit(1)
    )
    return session.scalars(stmt).first()


def consecutive_failures(session: Session, monitor_id: int) -> int:
    stmt = (
        select(CheckResult.status)
        .where(CheckResult.monitor_id == monitor_id)
        .order_by(CheckResult.checked_at.desc(), CheckResult.id.desc())
    )
    count = 0
    for (status,) in session.execute(stmt):
        if status != "down":
            break
        count += 1
    return count


def monitor_stats(session: Session, monitor: Monitor, window: str = "24h") -> MonitorStats:
    if window not in WINDOWS:
        raise ValueError(f"Window must be one of {sorted(WINDOWS)}")
    delta = WINDOWS[window]
    stmt = select(CheckResult).where(CheckResult.monitor_id == monitor.id)
    if delta is not None:
        since = datetime.now(timezone.utc) - delta
        stmt = stmt.where(CheckResult.checked_at >= since)
    checks = list(session.scalars(stmt.order_by(CheckResult.checked_at.asc())))

    total = len(checks)
    up = sum(1 for c in checks if c.status == "up")
    down = total - up
    uptime = round(up / total * 100, 2) if total else None
    times = [c.response_time_ms for c in checks if c.response_time_ms is not None]
    average = round(sum(times) / len(times), 2) if times else None

    latest = latest_check(session, monitor.id)
    current = latest.status if latest else "unknown"
    return MonitorStats(
        monitor_id=monitor.id,
        window=window,
        current_status=current,
        total_checks=total,
        up_checks=up,
        down_checks=down,
        uptime_percentage=uptime,
        average_response_time_ms=average,
        last_checked_at=latest.checked_at if latest else None,
        consecutive_failures=consecutive_failures(session, monitor.id),
    )


def status_summary(session: Session) -> StatusSummary:
    monitors = list(session.scalars(select(Monitor)))
    up = down = unknown = 0
    for monitor in monitors:
        latest = latest_check(session, monitor.id)
        if latest is None:
            unknown += 1
        elif latest.status == "up":
            up += 1
        else:
            down += 1

    open_incidents = len(
        list(session.scalars(select(Incident).where(Incident.ended_at.is_(None))))
    )

    if not monitors:
        overall = "unknown"
    elif down == 0 and unknown == 0:
        overall = "operational"
    elif down == len(monitors):
        overall = "down"
    else:
        overall = "degraded"

    return StatusSummary(
        total_monitors=len(monitors),
        enabled_monitors=sum(1 for m in monitors if m.enabled),
        up=up,
        down=down,
        unknown=unknown,
        open_incidents=open_incidents,
        overall=overall,
    )
