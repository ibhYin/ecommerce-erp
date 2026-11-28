"""业务异常体系与全局异常处理器。

约定：出错时统一响应的 code 等于 HTTP 状态码。
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger

logger = get_logger(__name__)


class BizError(Exception):
    """业务异常基类：子类用 status_code 类属性声明对应的 HTTP 状态码。"""

    status_code = 400

    def __init__(self, message: str = "业务错误"):
        self.message = message
        super().__init__(message)


class AuthError(BizError):
    status_code = 401


class PermissionDeniedError(BizError):
    status_code = 403


class NotFoundError(BizError):
    status_code = 404


class ConflictError(BizError):
    status_code = 409


class InsufficientStockError(ConflictError):
    """库存不足。"""


class InvalidTransitionError(ConflictError):
    """单据状态流转非法。"""


class IdempotencyConflictError(ConflictError):
    """幂等键冲突：同 key 不同请求内容。"""


class InvalidStockOperationError(ConflictError):
    """库存操作与当前余额不一致（数据异常）。"""


class QuantityLimitError(ConflictError):
    """数量超出单据允许的范围（超采、超退等）。"""


class MissingIdempotencyKeyError(BizError):
    status_code = 400


def _error_body(status_code: int, message: str, data=None) -> dict:
    return {"code": status_code, "message": message, "data": data}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(BizError)
    async def biz_error_handler(request: Request, exc: BizError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.status_code, exc.message),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.status_code, str(exc.detail)),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "loc": ".".join(str(p) for p in err.get("loc", [])),
                "msg": err.get("msg", ""),
                "type": err.get("type", ""),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_error_body(422, "参数错误", {"errors": errors}),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("未捕获异常: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_error_body(500, "服务器内部错误"),
        )
