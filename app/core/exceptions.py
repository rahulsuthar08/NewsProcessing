"""Domain exceptions and FastAPI exception handlers."""

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.logger import get_logger

logger = get_logger("exceptions")


def _serialize_validation_errors(errors: list) -> list:
    """Make Pydantic/FastAPI validation errors JSON-safe."""
    safe_errors: list = []
    for error in errors:
        item = dict(error)
        ctx = item.get("ctx")
        if isinstance(ctx, dict):
            item["ctx"] = {
                key: (str(value) if isinstance(value, BaseException) else value)
                for key, value in ctx.items()
            }
        safe_errors.append(item)
    return jsonable_encoder(safe_errors)


class ArticleAlreadyExistsError(Exception):
    """Raised when creating an article with a duplicate URL."""

    def __init__(self, url: str) -> None:
        self.url = url
        super().__init__(f"Article with URL already exists: {url}")


class InvalidQueryParameterError(Exception):
    """Raised when a query filter cannot be parsed."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized exception handlers for consistent API responses."""

    @app.exception_handler(ArticleAlreadyExistsError)
    async def article_already_exists_handler(
        request: Request,
        exc: ArticleAlreadyExistsError,
    ) -> JSONResponse:
        logger.warning("Duplicate URL rejected | url=%s | path=%s", exc.url, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": f"An article with this URL already exists: {exc.url}",
                "error_code": "ARTICLE_URL_CONFLICT",
            },
        )

    @app.exception_handler(InvalidQueryParameterError)
    async def invalid_query_parameter_handler(
        request: Request,
        exc: InvalidQueryParameterError,
    ) -> JSONResponse:
        logger.warning("Invalid query parameter | detail=%s | path=%s", exc.message, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "detail": exc.message,
                "error_code": "INVALID_QUERY_PARAMETER",
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        errors = _serialize_validation_errors(exc.errors())
        logger.warning("Validation failed | errors=%s | path=%s", errors, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": errors,
                "error_code": "VALIDATION_ERROR",
            },
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.error(
            "Integrity error | path=%s | error=%s",
            request.url.path,
            str(exc.orig) if getattr(exc, "orig", None) else str(exc),
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": "Database constraint violated. The URL may already exist.",
                "error_code": "INTEGRITY_ERROR",
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error | path=%s | error=%s", request.url.path, str(exc), exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "A database error occurred while processing the request.",
                "error_code": "DATABASE_ERROR",
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception | path=%s | error=%s", request.url.path, str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "An unexpected server error occurred.",
                "error_code": "INTERNAL_SERVER_ERROR",
            },
        )
