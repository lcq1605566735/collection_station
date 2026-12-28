"""模型连通性探测（OpenRouter / OpenAI 兼容的 chat/completions）。"""

from dataclasses import dataclass

import httpx

# @doc REQ-009 R1：只发 1 个 token 的最小探测请求
PROBE_TIMEOUT = 20.0
PROBE_PROMPT = "ping"
PROBE_MAX_TOKENS = 1
SITE_URL = "https://glint.studio"
SITE_TITLE = "GLINT"  # HTTP 头只能放 ASCII


@dataclass(frozen=True)
class ProbeResult:
    status: str  # ok | warn | offline
    message: str

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def chat_url(base_url: str) -> str:
    url = base_url.strip().rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    return f"{url}/chat/completions"


def _error_detail(payload: object) -> str:
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if isinstance(error, str):
            return error
    return ""


def probe_chat(base_url: str, api_key: str, model_name: str) -> ProbeResult:
    """@doc REQ-009 R1/R2/R4：真实发一次最小对话请求，按结果给出状态与提示。"""
    try:
        response = httpx.post(
            chat_url(base_url),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": SITE_URL,
                "X-OpenRouter-Title": SITE_TITLE,
            },
            json={
                "model": model_name,
                "messages": [{"role": "user", "content": PROBE_PROMPT}],
                "max_tokens": PROBE_MAX_TOKENS,
            },
            timeout=PROBE_TIMEOUT,
        )
    except httpx.TimeoutException:
        return ProbeResult("offline", "连接超时")
    except httpx.InvalidURL:
        return ProbeResult("offline", "接口地址无效")
    except httpx.HTTPError as exc:
        return ProbeResult("offline", f"网络错误：{exc}")
    if response.status_code == 429:
        return ProbeResult("warn", "上游限流（429）")
    if response.status_code >= 400:
        try:
            detail = _error_detail(response.json())
        except ValueError:
            detail = ""
        message = f"上游返回 {response.status_code}"
        if detail:
            message = f"{message}：{detail[:120]}"
        return ProbeResult("offline", message)
    return ProbeResult("ok", "连接正常")
