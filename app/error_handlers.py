import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from app.errors import ApiError, ErrorCode

logger = logging.getLogger(__name__)


class ErrorResponse(BaseModel):
    code: str
    detail: str


_CODES_BY_STATUS = {
    HTTPStatus.NOT_FOUND: ErrorCode.NOT_FOUND,
    HTTPStatus.METHOD_NOT_ALLOWED: ErrorCode.METHOD_NOT_ALLOWED,
}


def _respond(code: ErrorCode, headers: dict[str, str] | None = None) -> JSONResponse:
    body = ErrorResponse(code=code.name, detail=code.detail)
    return JSONResponse(body.model_dump(), status_code=code.status, headers=headers)


async def _on_api_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ApiError)  # noqa: S101 - 아래에서 이 타입으로만 등록한다
    return _respond(error.code)


async def _on_invalid_request(_: Request, __: Exception) -> JSONResponse:
    return _respond(ErrorCode.INVALID_REQUEST)


async def _on_http_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)  # noqa: S101
    code = _CODES_BY_STATUS.get(
        HTTPStatus(error.status_code), ErrorCode.INVALID_REQUEST
    )
    return _respond(code, dict(error.headers) if error.headers else None)


async def _on_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("%s %s 처리 실패", request.method, request.url.path, exc_info=error)
    return _respond(ErrorCode.INTERNAL_ERROR)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _on_api_error)
    app.add_exception_handler(RequestValidationError, _on_invalid_request)
    app.add_exception_handler(HTTPException, _on_http_error)
    app.add_exception_handler(Exception, _on_unexpected_error)
