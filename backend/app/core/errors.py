from typing import Any
import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class APIError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


def error_payload(request: Request, code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
        },
        "meta": {
            "requestId": getattr(request.state, "request_id", None),
        },
    }


def not_implemented(feature: str) -> APIError:
    return APIError(
        status_code=501,
        code="not_implemented",
        message=f"{feature} is not implemented yet.",
    )


def bad_request(code: str, message: str, details: dict[str, Any] | None = None) -> APIError:
    return APIError(400, code, message, details)


def forbidden(code: str, message: str, details: dict[str, Any] | None = None) -> APIError:
    return APIError(403, code, message, details)


def not_found(code: str, message: str, details: dict[str, Any] | None = None) -> APIError:
    return APIError(404, code, message, details)


def conflict(code: str, message: str, details: dict[str, Any] | None = None) -> APIError:
    return APIError(409, code, message, details)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIError)
    async def handle_api_error(request: Request, exc: APIError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error("APIError on %s %s: %s (%s)", request.method, request.url.path, exc.message, exc.code)
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(request, exc.code, exc.message, exc.details),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        details = exc.detail if isinstance(exc.detail, dict) else {}
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(request, "http_error", message, details),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=error_payload(
                request,
                "internal_server_error",
                "An unexpected error occurred.",
            ),
        )
