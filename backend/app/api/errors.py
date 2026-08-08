from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.exceptions import ErrorResponse
from app.domain.errors import (
    Conflict,
    DomainError,
    NotFound,
    RuleViolation,
    Unauthenticated,
)

_STATUS_BY_TYPE: tuple[tuple[type[DomainError], int], ...] = (
    (Unauthenticated, 401),
    (NotFound, 404),
    (Conflict, 409),
    (RuleViolation, 422),
)

_DEFAULT_STATUS = 400


def status_for(error: DomainError) -> int:
    for error_type, status in _STATUS_BY_TYPE:
        if isinstance(error, error_type):
            return status
    return _DEFAULT_STATUS


def error_response(
    status_code: int, code: str, message: str, detail: str | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(code=code, message=message, detail=detail).model_dump(
            exclude_none=True
        ),
    )


async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    return error_response(status_for(exc), exc.code, exc.message, exc.detail)
