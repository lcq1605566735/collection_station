"""REQ-037：parse-video 解析客户端（错误码映射 + 每秒 1 次串行排队）。

parse-video 的限流是每 IP 每秒 1 次（burst=1），连续请求会吃 429；这里用一把锁串行排队，
超限按 Retry-After 退避重试。日志与报错都不回显链接，避免泄露带签名的直链。
"""

from threading import Lock
from time import monotonic, sleep

import httpx

from app.core.config import settings
from app.core.responses import fail

MIN_INTERVAL = 1.0
MAX_RETRIES = 2
PARSE_PATH = "/api/v1/parse"

ERRORS = {
    "MISSING_PARAMETER": "视频链接缺失",
    "UNSUPPORTED_URL": "视频链接无法识别或平台不支持",
    "UNSUPPORTED_SOURCE": "视频链接无法识别或平台不支持",
    "ID_PARSE_NOT_SUPPORTED": "该平台不支持按 ID 解析，请提供分享链接",
    "PARSE_FAILED": "视频解析失败，请确认链接后重试",
    "UNAUTHORIZED": "视频解析服务鉴权失败，请检查配置",
    "RATE_LIMITED": "视频解析服务限流，请稍后重试",
    "INTERNAL_ERROR": "视频解析服务异常，请稍后重试",
}

_guard = Lock()
_next_at = 0.0


def _wait_turn() -> None:
    """串行排队：持锁等待到距上次请求满 1 秒，保证不并发打满限流。"""
    global _next_at
    with _guard:
        delay = _next_at - monotonic()
        if delay > 0:
            sleep(delay)
        _next_at = monotonic() + MIN_INTERVAL


def _retry_after(response: httpx.Response) -> float:
    try:
        value = float(response.headers.get("Retry-After") or 1)
    except ValueError:
        value = 1.0
    return min(max(value, 0.5), 5.0)


def _request(base: str, text: str) -> httpx.Response:
    try:
        return httpx.get(f"{base}{PARSE_PATH}", params={"url": text}, timeout=settings.PARSE_VIDEO_TIMEOUT)
    except httpx.TimeoutException:
        fail("视频解析超时，请稍后重试", status=504)
    except (httpx.HTTPError, httpx.InvalidURL):
        fail("视频解析服务不可用，请确认 parse-video 已启动", status=502)


def _result(response: httpx.Response) -> dict:
    try:
        payload = response.json()
    except ValueError:
        fail("视频解析服务响应异常", status=502)
    if not isinstance(payload, dict):
        fail("视频解析服务响应异常", status=502)
    error = payload.get("error")
    code = str(error.get("code") or "") if isinstance(error, dict) else ""
    if response.status_code == 429:
        fail(ERRORS["RATE_LIMITED"], status=429)
    if response.status_code >= 400 or payload.get("status") == "error":
        fail(ERRORS.get(code, "视频解析失败，请稍后重试"), status=502)
    if payload.get("code") not in (None, 200, "200", 0):
        fail(ERRORS["PARSE_FAILED"], status=502)
    data = payload.get("data")
    if not isinstance(data, dict):
        fail("视频解析服务响应异常", status=502)
    video_url = data.get("video_url")
    if not (isinstance(video_url, str) and video_url.strip().lower().startswith(("http://", "https://"))):
        fail("解析结果没有视频直链（可能是图集或直播）", status=502)
    author = data.get("author") if isinstance(data.get("author"), dict) else {}
    images = data.get("images") if isinstance(data.get("images"), list) else []
    return {
        "video_url": video_url.strip(),
        "title": str(data.get("title") or "").strip(),
        "author": str(author.get("name") or "").strip(),
        "cover_url": str(data.get("cover_url") or "").strip(),
        "images": [image.get("url") for image in images if isinstance(image, dict) and image.get("url")],
    }


def parse(text: str) -> dict:
    """调 parse-video 解析链接或分享文案，返回 video_url / title / author / cover_url / images。"""
    base = (settings.PARSE_VIDEO_BASE_URL or "").strip().rstrip("/")
    if not base:
        fail("未配置视频解析服务地址", status=400)
    for attempt in range(MAX_RETRIES + 1):
        _wait_turn()
        response = _request(base, text)
        if response.status_code != 429 or attempt == MAX_RETRIES:
            break
        sleep(_retry_after(response))
    return _result(response)
