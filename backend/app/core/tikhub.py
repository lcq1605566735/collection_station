"""TikHub 连通性探测：向渠道的关键词列表查询端点发一次最小搜索请求。"""

import json
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core import call_log

# @doc REQ-012 R1：微信系端点文档要求 30 秒超时，其余渠道取同一值
PROBE_TIMEOUT = 30.0
PROBE_KEYWORD = "测试"


@dataclass(frozen=True)
class ProbeResult:
    status: str
    message: str

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def split_endpoint(endpoint: str) -> tuple[str, str]:
    """目录里的端点写成「METHOD /path」。"""
    method, _, path = endpoint.partition(" ")
    return method.strip().upper(), path.strip()


def _detail(payload: Any) -> str:
    """@doc REQ-012 R4：上游错误信息取不到字符串时退化为紧凑 JSON，由调用方截断。"""
    if isinstance(payload, dict):
        for key in ("message_zh", "message", "detail"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value
            if isinstance(value, dict):
                nested = _detail(value)
                if nested:
                    return nested
            if value not in (None, "", [], {}):
                return json.dumps(value, ensure_ascii=False)
    return ""


def _fail_message(prefix: str, payload: Any) -> str:
    detail = _detail(payload)
    return f"{prefix}：{detail[:120]}" if detail else prefix


def _body_text(response: Any, payload: Any) -> str:
    """@doc REQ-036 R3：上游报错取响应体片段，取不到 JSON 时退化为原始文本。"""
    if payload is not None:
        return call_log.compact(payload)
    return str(getattr(response, "text", "") or "")


def probe_search(
    base_url: str,
    api_key: str,
    endpoint: str,
    keyword_param: str,
    extra: dict[str, Any] | None = None,
) -> ProbeResult:
    """@doc REQ-012 R1/R2/R4：真实发一次最小搜索请求，按结果给出状态与提示；每次调用写一条日志。"""
    method, path = split_endpoint(endpoint)
    url = f"{base_url.strip().rstrip('/')}{path}"
    payload: dict[str, Any] = {keyword_param: PROBE_KEYWORD, **(extra or {})}
    kwargs: dict[str, Any] = {
        "headers": {"Authorization": f"Bearer {api_key}"},
        "timeout": PROBE_TIMEOUT,
    }
    if method == "POST":
        kwargs["json"] = payload
    else:
        kwargs["params"] = payload

    started = time.perf_counter()

    def finish(
        result: ProbeResult,
        http_status: int | None = None,
        upstream_code: Any = None,
        upstream_error: str | None = None,
    ) -> ProbeResult:
        call_log.record(
            source="tikhub",
            action="probe",
            target=path,
            request=keyword_param,
            ok=result.ok,
            http_status=http_status,
            upstream_code=upstream_code,
            message=result.message,
            upstream_error=upstream_error,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        return result

    try:
        response = httpx.request(method, url, **kwargs)
    except httpx.TimeoutException as exc:
        return finish(
            ProbeResult("down", "连接超时"),
            upstream_error=f"{exc.__class__.__name__}: {exc}",
        )
    except httpx.InvalidURL as exc:
        return finish(
            ProbeResult("down", "接口地址无效"),
            upstream_error=f"{exc.__class__.__name__}: {exc}",
        )
    except httpx.HTTPError as exc:
        return finish(
            ProbeResult("down", f"网络错误：{exc}"),
            upstream_error=f"{exc.__class__.__name__}: {exc}",
        )

    status = response.status_code
    try:
        body: Any = response.json()
        parsed = True
    except ValueError:
        body = None
        parsed = False
    code = body.get("code") if isinstance(body, dict) else None

    if status == 429:
        return finish(
            ProbeResult("warn", "上游限流（429）"),
            http_status=status,
            upstream_code=code,
            upstream_error=_body_text(response, body if parsed else None),
        )
    if status >= 400:
        return finish(
            ProbeResult("down", _fail_message(f"上游返回 {status}", body)),
            http_status=status,
            upstream_code=code,
            upstream_error=_body_text(response, body if parsed else None),
        )
    if not parsed:
        return finish(
            ProbeResult("down", "上游返回的不是 JSON"),
            http_status=status,
            upstream_error=_body_text(response, None),
        )
    if code is not None and code != 200:
        return finish(
            ProbeResult("down", _fail_message(f"上游返回业务码 {code}", body)),
            http_status=status,
            upstream_code=code,
            upstream_error=_body_text(response, body),
        )
    return finish(ProbeResult("ok", "连接正常"), http_status=status, upstream_code=code)
