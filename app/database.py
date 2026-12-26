"""SQLAlchemy engine and session helpers.

Tables are created with ``Base.metadata.create_all`` at startup. That is
simple and honest for a single-instance SQLite deployment; there are no
migrations. If the schema changes, delete the local database file (or
point LINKPULSE_DATABASE_URL at a fresh file) and restart.
"""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Declarative base for all LinkPulse tables."""


def make_engine(database_url: str):
    connect_args = {}
    if database_url.startswith("sqlite"):
        # FastAPI may use a session from a different thread than the one
        # that created the connection.
        connect_args = {"check_same_thread": False}
    return create_engine(database_url, connect_args=connect_args, future=True)


def make_session_factory(engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a database session bound to this app instance."""
    factory = request.app.state.session_factory
    session = factory()
    try:
        yield session
    finally:
        session.close()
