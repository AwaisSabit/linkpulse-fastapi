"""Record check outcomes and maintain downtime incidents."""

from __future__ import annotations

from datetime import timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CheckResult, Incident, Monitor, utcnow
from app.services.checker import CheckOutcome, perform_check


def _open_incident(session: Session, monitor_id: int) -> Incident | None:
    stmt = (
        select(Incident)
        .where(Incident.monitor_id == monitor_id, Incident.ended_at.is_(None))
        .order_by(Incident.started_at.desc(), Incident.id.desc())
    )
    return session.scalars(stmt).first()


def apply_incident_rules(
    session: Session, monitor: Monitor, check: CheckResult
) -> Incident | None:
    """Open an incident on failure, close it on recovery.

    Repeated failures while an incident is already open do not create
    duplicate incidents. Returns the affected incident, if any.
    """
    open_incident = _open_incident(session, monitor.id)
    if check.status == "down":
        if open_incident is not None:
            return open_incident
        incident = Incident(
            monitor_id=monitor.id,
            started_at=check.checked_at,
            reason=check.error_message or "Check failed",
        )
        session.add(incident)
        session.flush()
        return incident

    if open_incident is not None:
        ended = check.checked_at
        started = open_incident.started_at
        # SQLite returns naive datetimes; normalise both to aware UTC.
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if ended.tzinfo is None:
            ended = ended.replace(tzinfo=timezone.utc)
        open_incident.ended_at = ended
        open_incident.duration_seconds = round(
            max((ended - started).total_seconds(), 0.0), 2
        )
        session.flush()
        return open_incident
    return None


def record_outcome(
    session: Session, monitor: Monitor, outcome: CheckOutcome
) -> CheckResult:
    check = CheckResult(
        monitor_id=monitor.id,
        checked_at=utcnow(),
        status=outcome.status,
        http_status_code=outcome.http_status_code,
        response_time_ms=outcome.response_time_ms,
        error_type=outcome.error_type,
        error_message=outcome.error_message,
    )
    session.add(check)
    session.flush()
    apply_incident_rules(session, monitor, check)
    session.commit()
    session.refresh(check)
    return check


def run_check(
    session: Session,
    monitor: Monitor,
    transport: httpx.BaseTransport | None = None,
    user_agent: str = "LinkPulse/1.0 (+uptime monitor)",
) -> CheckResult:
    """Perform a live check and persist the result plus incident changes."""
    outcome = perform_check(monitor, transport=transport, user_agent=user_agent)
    return record_outcome(session, monitor, outcome)
