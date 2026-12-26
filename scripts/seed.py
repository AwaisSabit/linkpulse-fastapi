"""Seed a few generic sample monitors.

Usage:
    python -m scripts.seed

Safe to run more than once: monitors that already exist (by name) are
skipped. Uses LINKPULSE_DATABASE_URL, same as the API.
"""

from __future__ import annotations

from sqlalchemy import select

from app.config import Settings
from app.database import Base, make_engine, make_session_factory
from app import models  # noqa: F401  (register tables)
from app.models import Monitor

SAMPLE_MONITORS = [
    {
        "name": "Example homepage",
        "url": "https://example.com/",
        "method": "GET",
        "expected_status_codes": [200],
        "interval_seconds": 300,
        "timeout_seconds": 10.0,
        "enabled": True,
        "tags": ["demo", "website"],
    },
    {
        "name": "Example org homepage",
        "url": "https://example.org/",
        "method": "HEAD",
        "expected_status_codes": [200],
        "interval_seconds": 600,
        "timeout_seconds": 10.0,
        "enabled": True,
        "tags": ["demo"],
    },
    {
        "name": "Local app health (disabled)",
        "url": "http://127.0.0.1:8000/health",
        "method": "GET",
        "expected_status_codes": [200],
        "interval_seconds": 60,
        "timeout_seconds": 5.0,
        "enabled": False,
        "tags": ["demo", "local"],
    },
]


def seed(settings: Settings | None = None) -> tuple[int, int]:
    """Insert sample monitors. Returns (created, skipped)."""
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(bind=engine)
    factory = make_session_factory(engine)
    created = skipped = 0
    with factory() as session:
        for sample in SAMPLE_MONITORS:
            existing = session.scalars(
                select(Monitor).where(Monitor.name == sample["name"])
            ).first()
            if existing is not None:
                skipped += 1
                continue
            session.add(Monitor(**sample))
            created += 1
        session.commit()
    return created, skipped


def main() -> None:
    created, skipped = seed()
    print(f"Seed complete: {created} created, {skipped} already existed.")


if __name__ == "__main__":
    main()
