"""REQ-037：视频直链下载（带 Referer 与浏览器 UA、.part 原子改名、大小与超时上限）。

平台 CDN 直链裸取会 403，必须带平台 Referer 与浏览器 UA；日志与报错都不回显直链。
"""

import ipaddress
import os
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

import httpx

from app.core.config import settings
from app.core.responses import fail

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")
PLATFORM_REFERER = {
    "bili": "https://www.bilibili.com/",
    "douyin": "https://www.douyin.com/",
    "xhs": "https://www.xiaohongshu.com/",
    "weibo": "https://weibo.com/",
    "kuaishou": "https://www.kuaishou.com/",
    "xigua": "https://www.ixigua.com/",
    "qqvideo": "https://v.qq.com/",
    "sohu": "https://tv.sohu.com/",
    "huya": "https://v.huya.com/",
    "acfun": "https://www.acfun.cn/",
    "twitter": "https://platform.twitter.com/",
}
CHUNK = 65536


def referer_for(platform: str, link: str) -> str:
    """平台 Referer：优先用已知平台域名，否则退回来源链接的站点根。"""
    known = PLATFORM_REFERER.get((platform or "").strip().lower())
    if known:
        return known
    parts = urlsplit(link) if link else None
    if parts and parts.scheme in ("http", "https") and parts.netloc.isascii():
        return f"{parts.scheme}://{parts.netloc}/"
    return ""


def _check(url: str) -> None:
    try:
        parts = urlsplit(url)
    except ValueError:
        fail("视频直链格式无效", status=502)
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host or not parts.netloc.isascii():
        fail("视频直链格式无效", status=502)
    if host == "localhost" or host.endswith(".local"):
        fail("视频直链指向内网地址", status=502)
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return
    if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved:
        fail("视频直链指向内网地址", status=502)


def _content_length(response: httpx.Response) -> int:
    try:
        return int(response.headers.get("content-length") or 0)
    except ValueError:
        return 0


def download(url: str, target: Path, referer: str) -> Path:
    """下载到 target.part，完成后原子改名；超限或超时直接放弃并删除半成品。"""
    _check(url)
    limit = settings.VIDEO_MAX_BYTES
    deadline = monotonic() + settings.VIDEO_DOWNLOAD_TIMEOUT
    part = target.with_name(target.name + ".part")
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if referer:
        headers["Referer"] = referer
    size = 0
    try:
        with httpx.Client(timeout=httpx.Timeout(15, read=30), follow_redirects=True, headers=headers) as client:
            with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    fail(f"视频下载被拒绝（HTTP {response.status_code}），请检查 Referer 配置或重新解析", status=502)
                if _content_length(response) > limit:
                    fail("视频文件超过大小上限", status=413)
                with part.open("wb") as file:
                    for chunk in response.iter_bytes(CHUNK):
                        if monotonic() > deadline:
                            fail("视频下载超时", status=504)
                        size += len(chunk)
                        if size > limit:
                            fail("视频文件超过大小上限", status=413)
                        file.write(chunk)
        if not size:
            fail("视频下载内容为空", status=502)
        os.replace(part, target)
        return target
    except (httpx.HTTPError, httpx.InvalidURL, OSError):
        fail("视频下载失败，请稍后重试", status=502)
    finally:
        part.unlink(missing_ok=True)
