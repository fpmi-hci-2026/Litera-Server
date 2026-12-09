"""SQLAlchemy database engine and session management with PostgreSQL + SQLite fallback."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Generator, Optional

from sqlalchemy import CHAR, create_engine, event, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import TypeDecorator

from app.config import get_settings

logger = logging.getLogger("litera.database")

SQLITE_FALLBACK_URL = "sqlite:///./litera.db"


class GUID(TypeDecorator):
    """Platform-independent GUID type: PostgreSQL UUID, SQLite CHAR(36)."""

    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(postgresql.UUID(as_uuid=False))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value: Optional[str], dialect: Any) -> Optional[str]:
        if value is None:
            return None
        return str(uuid.UUID(str(value)))

    def process_result_value(self, value: Optional[Any], dialect: Any) -> Optional[str]:
        if value is None:
            return None
        return str(value)


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def _build_engine(db_url: str) -> Engine:
    normalized = _normalize_db_url(db_url)
    if normalized.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
        kwargs: Dict[str, Any] = {"connect_args": connect_args}
        if ":memory:" in normalized:
            kwargs["poolclass"] = StaticPool
        eng = create_engine(normalized, **kwargs)

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
            dbapi_connection.create_function(
                "lower", 1, lambda s: s.lower() if isinstance(s, str) else s
            )

        return eng

    return create_engine(normalized, pool_pre_ping=True)


def create_engine_with_fallback(db_url: Optional[str] = None) -> Engine:
    """Create SQLAlchemy engine, falling back to SQLite if PostgreSQL is unreachable."""
    settings = get_settings()
    target_url = _normalize_db_url(db_url or settings.database_url)
    eng = _build_engine(target_url)

    if not target_url.startswith("sqlite") and settings.auto_sqlite_fallback:
        try:
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception as exc:
            logger.warning(
                "PostgreSQL unavailable (%s). Falling back to SQLite at %s.",
                exc,
                SQLITE_FALLBACK_URL,
            )
            eng.dispose()
            eng = _build_engine(SQLITE_FALLBACK_URL)

    return eng


engine: Engine = create_engine_with_fallback()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
