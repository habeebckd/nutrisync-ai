"""Application errors rendered in the contract's error envelope.

`{"error": {"code": "STRING_CODE", "message": "human text", "details": {...}|null}}`
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    code = "INTERNAL_ERROR"
    status_code = 500
    default_message = "Internal server error"

    def __init__(
        self,
        message: str | None = None,
        details: dict[str, Any] | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details
        self.headers = headers
        super().__init__(self.message)


class ValidationFailed(AppError):
    code, status_code, default_message = "VALIDATION_ERROR", 422, "Request validation failed"


class Unauthorized(AppError):
    code, status_code, default_message = "UNAUTHORIZED", 401, "Authentication required"


class Forbidden(AppError):
    code, status_code, default_message = "FORBIDDEN", 403, "You do not have permission to do this"


class NotFound(AppError):
    code, status_code, default_message = "NOT_FOUND", 404, "Resource not found"


class Conflict(AppError):
    code, status_code, default_message = "CONFLICT", 409, "Conflict"


class RateLimited(AppError):
    code, status_code, default_message = "RATE_LIMITED", 429, "Too many requests, slow down"


class ProviderCapabilityUnsupported(AppError):
    code, status_code = "PROVIDER_CAPABILITY_UNSUPPORTED", 409
    default_message = "This provider does not support that capability"


class ProviderUnavailable(AppError):
    code, status_code, default_message = "PROVIDER_UNAVAILABLE", 503, "Provider is unavailable"


class SafetyBlocked(AppError):
    code, status_code, default_message = "SAFETY_BLOCKED", 422, "Blocked by safety rules"


class AllergyConfirmationRequired(AppError):
    code, status_code = "ALLERGY_CONFIRMATION_REQUIRED", 409
    default_message = "This food conflicts with an allergy you listed. Confirm to log it anyway."


class SupervisionRequired(AppError):
    code, status_code = "SUPERVISION_REQUIRED", 422
    default_message = "Please follow targets from your doctor or dietitian."


class ConsentRequired(AppError):
    code, status_code, default_message = "CONSENT_REQUIRED", 403, "Explicit consent is required"


_STATUS_TO_CODE = {
    400: "VALIDATION_ERROR",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    503: "PROVIDER_UNAVAILABLE",
}


def error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def _clean_validation_errors(errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Never echo submitted values back (they may contain passwords or health text).
    return [
        {"loc": list(err.get("loc", ())), "msg": err.get("msg", ""), "type": err.get("type", "")}
        for err in errors
    ]


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(error_body(exc.code, exc.message, exc.details)),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=error_body(
                "VALIDATION_ERROR",
                "Request validation failed",
                {"errors": _clean_validation_errors(list(exc.errors()))},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_TO_CODE.get(exc.status_code, "INTERNAL_ERROR" if exc.status_code >= 500 else "ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(code, message),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content=error_body("INTERNAL_ERROR", "Internal server error"))
