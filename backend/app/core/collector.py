"""@doc REQ-013 R7-R12：按渠道目录真实请求 TikHub 搜索端点，并把结果解析成统一采集条目。

"""

from __future__ import annotations

import hashlib
import html
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx

from app.core import call_log
from app.core.search_catalog import CHANNELS
from app.core.tikhub import _detail as upstream_detail
from app.core.tikhub import split_endpoint

COLLECT_TIMEOUT = 60.0
MAX_PAGES = 20
DEFAULT_PAGE_SIZE = 20
_SHANGHAI = timezone(timedelta(hours=8))
_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class CollectItem:
    title: str
    url: str
    author: str = ""
    cover_url: str = ""
    content: str = ""
    likes: int = 0
    comments: int = 0
    shares: int = 0
    views: int = 0
    upvotes: int = 0
    publish_at: datetime | None = None
    # @doc REQ-014：入库时保存的原文链接（可带 xsec_token）；url 只作去重键
    original_url: str = ""


@dataclass
class PageResult:
    items: list[CollectItem] = field(default_factory=list)
    has_more: bool = False
    state: dict[str, Any] = field(default_factory=dict)


def url_hash(platform: str, url: str) -> str:
    """@doc REQ-013 R10：去重键，url 再长也能稳定命中。"""
    return hashlib.sha1(f"{platform}{url}".encode("utf-8")).hexdigest()


def strip_html(text: Any) -> str:
    return html.unescape(_TAG_RE.sub("", str(text or ""))).strip()


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _first_url(node: Any) -> str:
    if isinstance(node, dict):
        urls = node.get("url_list") or node.get("urls")
        if isinstance(urls, list) and urls:
            return str(urls[0])
        return str(node.get("url") or "")
    if isinstance(node, list) and node:
        return _first_url(node[0])
    return str(node or "")


def _normalize_url(url: str) -> str:
    text = url.strip()
    if text.startswith("//"):
        return f"https:{text}"
    return text


def _unix(value: Any) -> datetime | None:
    seconds = _int(value)
    if seconds <= 0:
        return None
    return datetime.fromtimestamp(seconds, tz=timezone.utc).replace(tzinfo=None)


def _day_ts(date_text: str, end: bool) -> int:
    moment = datetime.strptime(date_text, "%Y-%m-%d").replace(tzinfo=_SHANGHAI)
    if end:
        moment = moment + timedelta(hours=23, minutes=59, seconds=59)
    return int(moment.timestamp())


def parse_weibo_time(text: Any, now: datetime | None = None) -> datetime | None:
    """@doc REQ-013 R9：微博只给展示时间串，按北京时区还原成 UTC，无法识别时返回 None。"""
    raw = str(text or "").strip()
    raw = re.sub(r"\s+转赞人数超过\d+\s*$", "", raw)
    try:
        return _parse_weibo_time(raw, now)
    except (ValueError, OverflowError):
        return None


def _parse_weibo_time(raw: str, now: datetime | None) -> datetime | None:
    if not raw:
        return None
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    local_now = moment.astimezone(_SHANGHAI)
    match = re.match(r"^(\d+)\s*分钟前$", raw)
    if match:
        return (local_now - timedelta(minutes=int(match.group(1)))).astimezone(
            timezone.utc
        ).replace(tzinfo=None)
    match = re.match(r"^(\d+)\s*秒前$", raw)
    if match:
        return (local_now - timedelta(seconds=int(match.group(1)))).astimezone(
            timezone.utc
        ).replace(tzinfo=None)
    if raw in ("刚刚", "刚才"):
        return local_now.astimezone(timezone.utc).replace(tzinfo=None)
    for pattern, offset in ((r"^今天\s*(\d{1,2}):(\d{2})$", 0), (r"^昨天\s*(\d{1,2}):(\d{2})$", 1)):
        match = re.match(pattern, raw)
        if match:
            moment = local_now.replace(
                hour=int(match.group(1)), minute=int(match.group(2)), second=0, microsecond=0
            ) - timedelta(days=offset)
            return moment.astimezone(timezone.utc).replace(tzinfo=None)
    match = re.match(r"^(\d{1,2})月(\d{1,2})日\s*(\d{1,2}):(\d{2})$", raw)
    if match:
        year = local_now.year
        moment = datetime(
            year,
            int(match.group(1)),
            int(match.group(2)),
            int(match.group(3)),
            int(match.group(4)),
            tzinfo=_SHANGHAI,
        )
        if moment > local_now:
            moment = moment.replace(year=year - 1)
        return moment.astimezone(timezone.utc).replace(tzinfo=None)
    match = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:\s+(\d{1,2}):(\d{2}))?$", raw)
    if match:
        moment = datetime(
            int(match.group(1)),
            int(match.group(2)),
            int(match.group(3)),
            int(match.group(4) or 0),
            int(match.group(5) or 0),
            tzinfo=_SHANGHAI,
        )
        return moment.astimezone(timezone.utc).replace(tzinfo=None)
    return None


def build_params(platform: str, conds: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    """@doc REQ-013 R7/R8：把统一查询条件与翻页状态拼成该渠道的请求参数。"""
    channel = CHANNELS[platform]
    if platform == "wx" and (conds or {}).get("contentType", "article") != "article":
        raise ValueError("公众号当前仅实现文章采集，不支持非文章垂类")
    conditions = channel.get("conditions") or {}
    params: dict[str, Any] = dict(channel.get("probe") or {}) if platform in ("xhs", "wx") else {}
    for key, value in (conds or {}).items():
        if key == "keyword" or value in (None, "", []):
            continue
        cap = conditions.get(key)
        if not cap:
            continue
        param = cap["param"]
        if cap.get("type") == "daterange":
            start = value.get("start") if isinstance(value, dict) else None
            end = value.get("end") if isinstance(value, dict) else None
            if not start or not end:
                continue
            if "/" in param:
                first, second = [part.strip() for part in param.split("/", 1)]
                params[first] = _day_ts(start, end=False)
                params[second] = _day_ts(end, end=True)
            elif platform == "weibo":
                params[param] = f"custom:{start}-0:{end}-23"
            continue
        if "/" in param:
            first, second = [part.strip() for part in param.split("/", 1)]
            if isinstance(value, dict):
                if value.get("min") is not None:
                    params[first] = value["min"]
                if value.get("max") is not None:
                    params[second] = value["max"]
            continue
        params[param] = value

    for cap in conditions.values():
        param = cap["param"]
        if not cap.get("required") or "/" in param or param in params:
            continue
        options = cap.get("options") or []
        params[param] = options[0]["value"] if options else DEFAULT_PAGE_SIZE

    if platform == "zhihu" and "limit" in params:
        params["limit"] = str(params["limit"])
    if platform == "bili" and "duration" in params:
        params["duration"] = _int(params["duration"])

    params[channel["keywordParam"]] = str(state.get("keyword") or (conds or {}).get("keyword") or "")
    params.update(_paging_params(platform, conds, state))
    if platform == "zhihu" and any(params.get(key) for key in ("sort", "vertical", "time_interval")):
        params["search_source"] = "Filter"
    return params


def _paging_params(platform: str, conds: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    if platform == "douyin":
        params: dict[str, Any] = {"cursor": _int(state.get("cursor"))}
        if state.get("search_id"):
            params["search_id"] = state["search_id"]
        if state.get("backtrace"):
            params["backtrace"] = state["backtrace"]
        return params
    if platform in ("bili", "weibo"):
        return {"page": max(1, _int(state.get("page")) or 1)}
    if platform == "zhihu":
        params = {"offset": str(_int(state.get("offset")))}
        if state.get("search_hash_id"):
            params["search_hash_id"] = state["search_hash_id"]
        return params
    if platform == "xhs":
        params = {"page": max(1, _int(state.get("page")) or 1)}
        for key in ("search_id", "search_session_id"):
            if state.get(key):
                params[key] = state[key]
        return params
    if platform == "wx":
        return {"offset": state.get("offset", 0), "cursor": state.get("cursor")}
    return {}


def _body_text(response: Any, payload: Any) -> str:
    """@doc REQ-036 R3：上游报错取响应体片段，取不到 JSON 时退化为原始文本。"""
    if payload is not None:
        return call_log.compact(payload)
    return str(getattr(response, "text", "") or "")


def fetch_payload(
    base_url: str, api_key: str, endpoint: str, params: dict[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    """@doc REQ-013 R7/R12：真实发一次搜索请求；失败返回 (None, 原因)。每次调用写一条日志。"""
    method, path = split_endpoint(endpoint)
    url = f"{base_url.strip().rstrip('/')}{path}"
    kwargs: dict[str, Any] = {
        "headers": {"Authorization": f"Bearer {api_key}"},
        "timeout": COLLECT_TIMEOUT,
    }
    if method == "POST":
        kwargs["json"] = params
    else:
        kwargs["params"] = params

    started = time.perf_counter()

    def finish(
        payload: dict[str, Any] | None,
        error: str | None,
        http_status: int | None = None,
        upstream_code: Any = None,
        upstream_error: str | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        call_log.record(
            source="tikhub",
            action="collect",
            target=path,
            request=params,
            ok=error is None,
            http_status=http_status,
            upstream_code=upstream_code,
            message=error or "调用成功",
            upstream_error=upstream_error,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        return payload, error

    try:
        response = httpx.request(method, url, **kwargs)
    except httpx.TimeoutException as exc:
        return finish(None, "连接超时", upstream_error=f"{exc.__class__.__name__}: {exc}")
    except httpx.InvalidURL as exc:
        return finish(None, "接口地址无效", upstream_error=f"{exc.__class__.__name__}: {exc}")
    except httpx.HTTPError as exc:
        return finish(None, f"网络错误：{exc}", upstream_error=f"{exc.__class__.__name__}: {exc}")

    status = response.status_code
    if status == 429:
        return finish(None, "上游限流（429）", http_status=status, upstream_error=_body_text(response, None))
    try:
        body: Any = response.json()
        parsed = True
    except ValueError:
        body = None
        parsed = False
    code = body.get("code") if isinstance(body, dict) else None
    if status >= 400:
        detail = upstream_detail(body)
        return finish(
            None,
            f"上游返回 {status}：{detail[:160]}" if detail else f"上游返回 {status}",
            http_status=status,
            upstream_code=code,
            upstream_error=_body_text(response, body if parsed else None),
        )
    if not isinstance(body, dict):
        return finish(
            None, "上游返回的不是 JSON", http_status=status,
            upstream_error=_body_text(response, body if parsed else None),
        )
    if code is not None and code != 200:
        detail = upstream_detail(body)
        return finish(
            None,
            f"上游返回业务码 {code}：{detail[:160]}" if detail else f"上游返回业务码 {code}",
            http_status=status,
            upstream_code=code,
            upstream_error=_body_text(response, body),
        )
    return finish(body, None, http_status=status, upstream_code=code)


def parse_page(platform: str, payload: dict[str, Any], state: dict[str, Any]) -> PageResult:
    """@doc REQ-013 R9：按渠道把响应解析成统一条目；未登记解析器时抛 ValueError。"""
    if not isinstance(payload, dict):
        raise ValueError("上游响应不是对象")
    if payload.get("code") not in (None, 200, "200") or payload.get("error"):
        raise ValueError("上游业务失败")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("上游响应缺少 data")
    if platform == "douyin":
        return _parse_douyin(data)
    if platform == "bili":
        return _parse_bili(data, state)
    if platform == "weibo":
        return _parse_weibo(data, state)
    if platform == "zhihu":
        return _parse_zhihu(data, state)
    if platform == "xhs":
        return _parse_xhs(data, state)
    if platform == "wx":
        return _parse_wx(data, state)
    raise ValueError(f"{platform} 渠道的响应解析未登记")


def _flag(value: Any, label: str, default: bool | None = None) -> bool:
    if value is None and default is not None:
        return default
    if isinstance(value, (bool, int, str)):
        if value in (True, 1, "1", "true"):
            return True
        if value in (False, 0, "0", "false"):
            return False
    raise ValueError(f"{label}标记无效")


def _position(value: Any, label: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError(f"{label}无效")
    number = int(value)
    if number < minimum:
        raise ValueError(f"{label}无效")
    return number


def _parse_xhs(data: dict[str, Any], state: dict[str, Any]) -> PageResult:
    if not _flag(data.get("success"), "小红书 success", True) or data.get("code") not in (None, 0, "0"):
        raise ValueError("小红书上游业务失败")
    inner = data.get("data")
    if not isinstance(inner, dict) or not isinstance(inner.get("items"), list):
        raise ValueError("小红书响应缺少笔记列表")
    rows = inner["items"]
    items: list[CollectItem] = []
    for row in rows:
        if not isinstance(row, dict) or row.get("model_type") != "note":
            continue
        note = row.get("note")
        if not isinstance(note, dict):
            continue
        note_id = str(note.get("id") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", note_id):
            continue
        title = strip_html(note.get("title"))
        desc = strip_html(note.get("desc"))
        user = note.get("user") if isinstance(note.get("user"), dict) else {}
        images = note.get("images_list") if isinstance(note.get("images_list"), list) else []
        cover_index = _int(note.get("cover_image_index"))
        cover = images[cover_index if 0 <= cover_index < len(images) else 0] if images else {}
        cover_url = (cover.get("url") or cover.get("url_size_large") or "") if isinstance(cover, dict) else ""
        items.append(
            CollectItem(
                title=title[:200] or desc[:200] or f"小红书笔记 {note_id}",
                url=f"https://www.xiaohongshu.com/explore/{note_id}",
                author=strip_html(user.get("nickname")),
                cover_url=_normalize_url(str(cover_url)),
                content=desc or title,
                likes=_int(note.get("liked_count")),
                comments=_int(note.get("comments_count")),
                shares=_int(note.get("shared_count")),
                publish_at=_unix(note.get("timestamp")),
            )
        )
    page = max(1, _int(state.get("page")) or _int(data.get("page")) or 1)
    more = data.get("has_more", inner.get("has_more"))
    has_more = _flag(more, "小红书 has_more", bool(rows))
    next_page = page + 1
    if has_more and "next_page" in data:
        next_page = _position(data["next_page"], "小红书 next_page", 1)
        if next_page < page:
            raise ValueError("小红书分页位置回退")
    next_state = {"page": next_page}
    for key in ("search_id", "search_session_id"):
        value = state.get(key) or data.get(key)
        if value:
            next_state[key] = value
    return PageResult(
        items=items,
        has_more=has_more,
        state=next_state,
    )


def _wx_views(source: dict[str, Any]) -> int:
    tags = source.get("tag") if isinstance(source.get("tag"), list) else []
    for tag in tags:
        if not isinstance(tag, dict):
            continue
        match = re.fullmatch(r"阅读\s*([\d,]+(?:\.\d+)?)\s*(万|亿)?\+?", strip_html(tag.get("title")))
        if match:
            scale = {"万": 10000, "亿": 100000000}.get(match.group(2), 1)
            try:
                return int(float(match.group(1).replace(",", "")) * scale)
            except (ValueError, OverflowError):
                continue
    return 0


def _parse_wx(data: dict[str, Any], state: dict[str, Any]) -> PageResult:
    if data.get("error") or data.get("code") not in (None, 0, "0", 200, "200"):
        raise ValueError("公众号上游业务失败")
    if data.get("business_type") not in (None, 2, "2", "article"):
        raise ValueError("公众号当前仅实现文章采集，不支持非文章垂类")
    rows = data.get("items")
    if not isinstance(rows, list):
        raise ValueError("公众号响应缺少文章列表（需要 raw=false）")
    items: list[CollectItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        url = _normalize_url(html.unescape(str(row.get("doc_url") or "")))
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        if parts.scheme not in ("http", "https") or parts.hostname != "mp.weixin.qq.com":
            continue
        if parts.path != "/s" and not parts.path.startswith("/s/"):
            continue
        title = strip_html(row.get("title"))
        source = row.get("source") if isinstance(row.get("source"), dict) else {}
        items.append(
            CollectItem(
                title=title[:200] or "公众号文章",
                url=url,
                author=strip_html(source.get("title")),
                cover_url=_normalize_url(str(row.get("thumbUrl") or "")),
                content=strip_html(row.get("desc")) or title,
                views=_wx_views(source),
                publish_at=_unix(row.get("timestamp") or row.get("date")),
            )
        )
    cursor = data.get("cursor")
    ended = _flag(data.get("no_more"), "公众号 no_more", False)
    more = _flag(data.get("continue_flag"), "公众号 continue_flag", False) if ended else _flag(
        data.get("continue_flag"), "公众号 continue_flag"
    )
    has_more = more and not ended
    if has_more and (not isinstance(cursor, str) or not cursor.strip()):
        raise ValueError("公众号响应缺少有效分页游标")
    offset = data.get("offset", state.get("offset", 0))
    if has_more:
        _position(offset, "公众号 offset")
    return PageResult(
        items=items,
        has_more=has_more,
        state={"cursor": cursor, "offset": offset},
    )


def _parse_douyin(data: dict[str, Any]) -> PageResult:
    if data.get("status_code") not in (None, 0, "0"):
        raise ValueError("抖音上游业务失败")
    rows = data.get("data") if "data" in data else data.get("aweme_list")
    if not isinstance(rows, list):
        raise ValueError("抖音响应缺少视频列表")
    more = data.get("has_more")
    if more not in (True, False, 0, 1, "0", "1"):
        raise ValueError("抖音响应缺少有效 has_more 标记")
    has_more = more in (True, 1, "1")
    cursor = data.get("cursor")
    if has_more and (isinstance(cursor, bool) or not re.fullmatch(r"\d+", str(cursor))):
        raise ValueError("抖音响应缺少有效分页游标")
    items: list[CollectItem] = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("抖音视频列表条目不是对象")
        if "aweme_info" in row:
            info = row["aweme_info"]
        elif "aweme_id" in row:
            info = row
        elif "type" in row and row["type"] not in (1, "1"):
            continue
        else:
            raise ValueError("抖音视频条目结构无效")
        if not isinstance(info, dict):
            raise ValueError("抖音 aweme_info 不是对象")
        aweme_id = str(info.get("aweme_id") or "").strip()
        if aweme_id and not re.fullmatch(r"[A-Za-z0-9_-]+", aweme_id):
            raise ValueError("抖音视频标识无效")
        url = f"https://www.douyin.com/video/{aweme_id}" if aweme_id else _normalize_url(
            str(info.get("share_url") or "")
        )
        if not url or urlsplit(url).scheme not in ("http", "https") or not urlsplit(url).netloc:
            raise ValueError("抖音视频缺少有效链接或标识")
        desc = strip_html(info.get("desc"))
        stats = info.get("statistics") if isinstance(info.get("statistics"), dict) else {}
        author = info.get("author") if isinstance(info.get("author"), dict) else {}
        video = info.get("video") if isinstance(info.get("video"), dict) else {}
        items.append(
            CollectItem(
                title=desc[:200] or f"抖音视频 {aweme_id}",
                url=url,
                author=str(author.get("nickname") or ""),
                cover_url=_first_url(video.get("cover")),
                content=desc,
                likes=_int(stats.get("digg_count")),
                comments=_int(stats.get("comment_count")),
                shares=_int(stats.get("share_count")),
                views=_int(stats.get("play_count")),
                publish_at=_unix(info.get("create_time")),
            )
        )
    log_pb = data.get("log_pb") if isinstance(data.get("log_pb"), dict) else {}
    return PageResult(
        items=items,
        has_more=has_more,
        state={
            "cursor": _int(data.get("cursor")),
            "search_id": str(log_pb.get("impr_id") or ""),
            "backtrace": str(data.get("backtrace") or ""),
        },
    )


def _parse_bili(data: dict[str, Any], state: dict[str, Any]) -> PageResult:
    if data.get("code") not in (None, 0, "0") or data.get("error"):
        raise ValueError("B 站上游业务失败")
    inner = data.get("data") if isinstance(data.get("data"), dict) else {}
    rows = inner.get("result")
    if not isinstance(rows, list):
        raise ValueError("B 站响应缺少结果列表")
    items: list[CollectItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        bvid = str(row.get("bvid") or "").strip()
        url = (
            f"https://www.bilibili.com/video/{bvid}"
            if bvid
            else _normalize_url(str(row.get("arcurl") or ""))
        )
        if not url:
            continue
        title = strip_html(row.get("title"))
        description = strip_html(row.get("description"))
        items.append(
            CollectItem(
                title=title[:200] or "B 站视频",
                url=url,
                author=str(row.get("author") or ""),
                cover_url=_normalize_url(str(row.get("pic") or "")),
                content=description or title,
                likes=_int(row.get("like")),
                comments=_int(row.get("review")),
                views=_int(row.get("play")),
                publish_at=_unix(row.get("pubdate")),
            )
        )
    current = max(1, _int(state.get("page")) or 1)
    page = _position(inner.get("page", current), "B 站 page", 1)
    if page != current:
        raise ValueError("B 站响应页码与请求不一致")
    total_pages = _position(inner["numPages"], "B 站 numPages") if "numPages" in inner else None
    return PageResult(
        items=items,
        has_more=page < total_pages if total_pages is not None else bool(rows),
        state={"page": page + 1},
    )


def _parse_weibo(data: dict[str, Any], state: dict[str, Any]) -> PageResult:
    if data.get("error") or data.get("code") not in (None, 0, "0", 200, "200"):
        raise ValueError("微博上游业务失败")
    parsed = data.get("parsed_data") if isinstance(data.get("parsed_data"), dict) else {}
    if not _flag(parsed.get("parse_success"), "微博 parse_success", True):
        raise ValueError("微博上游解析失败")
    rows = parsed.get("results")
    if not isinstance(rows, list):
        raise ValueError("微博响应缺少结果列表")
    items: list[CollectItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        url = _normalize_url(str(row.get("post_url") or ""))
        if not url:
            continue
        content = strip_html(row.get("content"))
        media = row.get("media") if isinstance(row.get("media"), dict) else {}
        interaction = row.get("interaction") if isinstance(row.get("interaction"), dict) else {}
        images = media.get("images") if isinstance(media.get("images"), list) else []
        headline = re.sub(r"\s+", " ", content).strip()
        items.append(
            CollectItem(
                title=headline[:60] or f"微博 {row.get('weibo_id') or ''}".strip(),
                url=url,
                author=str(row.get("user_nick") or row.get("user_name") or ""),
                cover_url=_first_url(images[0]) if images else "",
                content=content,
                likes=_int(interaction.get("like_count")),
                comments=_int(interaction.get("comment_count")),
                shares=_int(interaction.get("repost_count")),
                publish_at=parse_weibo_time(row.get("publish_time")),
            )
        )
    page = max(1, _int(state.get("page")) or 1)
    return PageResult(items=items, has_more=bool(rows), state={"page": page + 1})


def _zhihu_url(obj: dict[str, Any]) -> str:
    url = _normalize_url(str(obj.get("url") or obj.get("slave_url") or ""))
    question = obj.get("question") if isinstance(obj.get("question"), dict) else None
    if question and question.get("url") and obj.get("id"):
        match = re.search(r"/questions/(\d+)", str(question["url"]))
        if match:
            return f"https://www.zhihu.com/question/{match.group(1)}/answer/{obj['id']}"
    match = re.match(r"https://api\.zhihu\.com/articles/(\d+)", url)
    if match:
        return f"https://www.zhihu.com/p/{match.group(1)}"
    return url


def _parse_zhihu(data: dict[str, Any], state: dict[str, Any]) -> PageResult:
    if data.get("error") or data.get("code") not in (None, 0, "0", 200, "200"):
        raise ValueError("知乎上游业务失败")
    rows = data.get("data")
    if not isinstance(rows, list):
        raise ValueError("知乎响应缺少内容列表")
    items: list[CollectItem] = []
    for row in rows:
        if not isinstance(row, dict) or row.get("type") != "search_result":
            continue
        obj = row.get("object")
        if not isinstance(obj, dict) or obj.get("type") not in ("answer", "article", "zvideo"):
            continue
        url = _zhihu_url(obj)
        if not url:
            continue
        body = obj.get("body") if isinstance(obj.get("body"), dict) else obj
        title = strip_html(body.get("title") or obj.get("title"))
        description = strip_html(
            body.get("description") or obj.get("excerpt") or obj.get("content")
        )
        author = ""
        authors = body.get("authors") if isinstance(body.get("authors"), list) else []
        if authors and isinstance(authors[0], dict):
            author = str(authors[0].get("name") or "")
        if not author and isinstance(obj.get("author"), dict):
            author = str(obj["author"].get("name") or "")
        images = body.get("images") if isinstance(body.get("images"), list) else []
        thumbnail_info = obj.get("thumbnail_info")
        thumbnails = thumbnail_info.get("thumbnails", []) if isinstance(thumbnail_info, dict) else []
        cover = _normalize_url(_first_url(body.get("show_image")) or _first_url(images) or _first_url(thumbnails))
        upvotes = _int(obj.get("voteup_count") or body.get("voteup_count"))
        items.append(
            CollectItem(
                title=title[:200] or "知乎内容",
                url=url,
                author=author,
                cover_url=cover,
                content=description or title,
                likes=upvotes,
                upvotes=upvotes,
                comments=_int(obj.get("comment_count") or body.get("comment_count")),
                publish_at=_unix(
                    body.get("publish_at") or obj.get("created_time") or obj.get("created")
                ),
            )
        )
    paging = data.get("paging") if isinstance(data.get("paging"), dict) else {}
    ended = _flag(paging.get("is_end"), "知乎 is_end")
    next_state = {"offset": _int(state.get("offset"))}
    if state.get("search_hash_id"):
        next_state["search_hash_id"] = state["search_hash_id"]
    if not ended:
        link = paging.get("next")
        if not isinstance(link, str) or not link.strip():
            raise ValueError("知乎响应缺少下一页位置")
        query = parse_qs(urlsplit(link).query, keep_blank_values=True)
        offsets = query.get("offset", [])
        if len(offsets) != 1:
            raise ValueError("知乎下一页 offset 无效")
        offset = _position(offsets[0], "知乎 offset")
        if offset < next_state["offset"]:
            raise ValueError("知乎分页位置回退")
        next_state["offset"] = offset
        hashes = query.get("search_hash_id", [])
        if len(hashes) > 1:
            raise ValueError("知乎搜索会话参数无效")
        if hashes and hashes[0]:
            next_state["search_hash_id"] = hashes[0]
    return PageResult(items=items, has_more=not ended, state=next_state)
