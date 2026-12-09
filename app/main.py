"""FastAPI application entrypoint for Litera-Server."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.cache import cache_service
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.errors import http_exception_handler, validation_exception_handler
from app.routers import auth, books, branches, cart, categories, inventory, orders
from app.seed import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database schema and seed initial data on startup."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    """Construct and configure FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Официальный REST API бэкенд программного комплекса «Litera» "
            "(Web, Mobile, Warehouse). Поддерживает поиск книг, чтение превью, "
            "синхронизацию корзины, оформление заказов и складской учет."
        ),
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.get_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.add_exception_handler(HTTPException, http_exception_handler)
    application.add_exception_handler(RequestValidationError, validation_exception_handler)

    prefix = settings.api_v1_prefix
    application.include_router(auth.router, prefix=prefix)
    application.include_router(books.router, prefix=prefix)
    application.include_router(categories.router, prefix=prefix)
    application.include_router(branches.router, prefix=prefix)
    application.include_router(inventory.router, prefix=prefix)
    application.include_router(cart.router, prefix=prefix)
    application.include_router(orders.router, prefix=prefix)

    @application.get("/health", tags=["Health"])
    def health_check() -> Dict[str, Any]:
        """Check database and Redis connectivity."""
        db_status = "ok"
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception as exc:
            db_status = f"error: {exc}"

        return {
            "status": "ok" if db_status == "ok" else "degraded",
            "service": "litera-server",
            "version": settings.app_version,
            "database": db_status,
            "cache": cache_service.ping(),
        }

    @application.get("/", tags=["Health"])
    def root() -> Dict[str, str]:
        """Service metadata and Swagger documentation pointer."""
        return {
            "service": "Litera API",
            "version": settings.app_version,
            "docs": "/docs",
            "openapi": f"{prefix}/openapi.json",
            "health": "/health",
        }

    return application


app = create_app()
