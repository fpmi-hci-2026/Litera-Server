"""Consistent OpenAPI ErrorResponse helpers and exception handlers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

STATUS_ERROR_CODES: Dict[int, str] = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    500: "INTERNAL_SERVER_ERROR",
}


def build_error_payload(
    status_code: int,
    message: str,
    error_code: Optional[str] = None,
    details: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Construct an OpenAPI ErrorResponse dictionary."""
    payload: Dict[str, Any] = {
        "status": status_code,
        "error": error_code or STATUS_ERROR_CODES.get(status_code, "ERROR"),
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if details is not None:
        payload["details"] = details
    return payload


async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    """Format HTTPException responses according to OpenAPI ErrorResponse."""
    if isinstance(exc.detail, dict) and "error" in exc.detail and "message" in exc.detail:
        payload = exc.detail
    else:
        payload = build_error_payload(exc.status_code, str(exc.detail))
    return JSONResponse(status_code=exc.status_code, content=payload, headers=exc.headers)


async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Format Pydantic/FastAPI validation errors according to OpenAPI ErrorResponse."""
    details: List[Dict[str, str]] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        details.append({"field": loc or "request", "issue": str(err.get("msg", "Invalid value"))})
    payload = build_error_payload(
        status.HTTP_400_BAD_REQUEST,
        "Переданы некорректные параметры запроса",
        error_code="VALIDATION_ERROR",
        details=details,
    )
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content=payload)
