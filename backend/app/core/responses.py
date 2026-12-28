from typing import Any, NoReturn


class ApiError(Exception):
    """业务异常，由 main.py 的异常处理器转成同一包络的 JSON 响应。"""

    def __init__(
        self,
        message: str,
        status: int = 400,
        code: int | None = None,
        data: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = status if code is None else code
        self.data = data


def ok(data: Any = None, message: str = "ok") -> dict[str, Any]:
    return {"code": 0, "message": message, "data": data}


def page(
    items: list[Any],
    total: int,
    page: int = 1,
    size: int = 20,
    message: str = "ok",
) -> dict[str, Any]:
    return ok({"items": items, "total": total, "page": page, "size": size}, message)


def fail(
    message: str,
    status: int = 400,
    code: int | None = None,
    data: Any = None,
) -> NoReturn:
    raise ApiError(message, status=status, code=code, data=data)


def open_page(
    items: list[Any],
    total: int,
    page: int,
    size: int,
    rate_limit: dict[str, Any],
) -> dict[str, Any]:
    # @doc api.md 第 10 节：对外开放接口的包络含 rate_limit，不带 message
    return {
        "code": 0,
        "data": {"items": items, "total": total, "page": page, "size": size},
        "rate_limit": rate_limit,
    }
