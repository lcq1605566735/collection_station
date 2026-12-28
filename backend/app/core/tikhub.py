"""TikHub 连通性探测：向渠道的关键词列表查询端点发一次最小搜索请求。"""

import json
from dataclasses import dataclass
from typing import Any

import httpx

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


def probe_search(
    base_url: str,
    api_key: str,
    endpoint: str,
    keyword_param: str,
    extra: dict[str, Any] | None = None,
) -> ProbeResult:
    """@doc REQ-012 R1/R2/R4：真实发一次最小搜索请求，按结果给出状态与提示。"""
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

    try:
        response = httpx.request(method, url, **kwargs)
    except httpx.TimeoutException:
        return ProbeResult("down", "连接超时")
    except httpx.InvalidURL:
        return ProbeResult("down", "接口地址无效")
    except httpx.HTTPError as exc:
        return ProbeResult("down", f"网络错误：{exc}")

    if response.status_code == 429:
        return ProbeResult("warn", "上游限流（429）")
    if response.status_code >= 400:
        try:
            body: Any = response.json()
        except ValueError:
            body = None
        return ProbeResult("down", _fail_message(f"上游返回 {response.status_code}", body))

    try:
        body = response.json()
    except ValueError:
        return ProbeResult("down", "上游返回的不是 JSON")
    code = body.get("code") if isinstance(body, dict) else None
    if code is not None and code != 200:
        return ProbeResult("down", _fail_message(f"上游返回业务码 {code}", body))
    return ProbeResult("ok", "连接正常")
