"""Pytest fixtures providing isolated in-memory SQLite database and TestClient."""

from __future__ import annotations

from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

import app.main as main_module
from app.cache import cache_service
from app.database import Base, create_engine_with_fallback, get_db
from app.seed import seed_database


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create a fresh in-memory SQLite database seeded with domain data."""
    test_engine = create_engine_with_fallback("sqlite:///:memory:")
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    Base.metadata.create_all(bind=test_engine)
    db = testing_session_local()
    seed_database(db)
    db.close()

    cache_service._memory_store.clear()

    orig_engine = main_module.engine
    orig_session_local = main_module.SessionLocal
    main_module.engine = test_engine
    main_module.SessionLocal = testing_session_local

    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        main_module.engine = orig_engine
        main_module.SessionLocal = orig_session_local
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide FastAPI TestClient wired to the isolated test DB session."""
    test_engine = db_session.get_bind()
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def _override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    main_module.app.dependency_overrides[get_db] = _override_get_db
    with TestClient(main_module.app) as test_client:
        yield test_client
    main_module.app.dependency_overrides.clear()
