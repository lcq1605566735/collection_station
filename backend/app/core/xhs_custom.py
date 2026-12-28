"""@doc REQ-014：自定义小红书工具，对接本机 xhs_im_console 的单次查询接口。

账号与 Cookie 由使用者在该服务里自行维护，本模块只做搜索、取详情与本地筛选，
不请求也不保存任何登录凭据。
"""

from __future__ import annotations

import re
import time
from typing import Any

import httpx

from datetime import datetime, timedelta, timezone

from app.core.collector import CollectItem, PageResult
from app.core.db import utcnow

DEFAULT_BASE_URL = "http://127.0.0.1:8765"
TIMEOUT = 30.0
PAGE_INTERVAL = 4.0
DETAIL_INTERVAL = 2.0
MAX_PAGE = 100
SORTS = {
    "general": 0,
    "time_descending": 1,
    "popularity_descending": 2,
    "comment_descending": 3,
    "collect_descending": 4,
}
PUBLISH_DAYS = {"一天内": 1, "一周内": 7, "半年内": 183}
_COUNT_RE = re.compile(r"\d+(?:\.\d+)?")


class CustomError(RuntimeError):
    pass


def count(value: Any) -> int:
    """互动数按展示文案换算：155、999+、1.2万、3亿。"""
    text = str(value or "").replace(",", "")
    match = _COUNT_RE.search(text)
    if not match:
        return 0
    amount = float(match.group())
    if "亿" in text:
        amount *= 100_000_000
    elif "万" in text:
        amount *= 10_000
    return int(amount)


def _get(base_url: str, path: str, params: dict[str, Any]) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}{path}"
    query = {key: value for key, value in params.items() if value not in (None, "")}
    try:
        response = httpx.get(url, params=query, timeout=TIMEOUT)
    except httpx.RequestError as exc:
        raise CustomError(f"本地采集服务不可达（{exc.__class__.__name__}）") from exc
    if response.status_code != 200:
        try:
            reason = str(response.json().get("error") or "")
        except ValueError:
            reason = ""
        raise CustomError(reason or f"本地采集服务返回 {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise CustomError("本地采集服务返回的不是 JSON") from exc
    return payload if isinstance(payload, dict) else {}


def _to_item(note: dict[str, Any]) -> CollectItem | None:
    note_id = str(note.get("id") or "").strip()
    link = str(note.get("link") or "").strip()
    if not note_id and not link:
        return None
    author = note.get("author") or {}
    token = str(note.get("xsec_token") or "").strip()
    if note_id and token and "xsec_token=" not in link:
        link = (f"https://www.xiaohongshu.com/explore/{note_id}"
                f"?xsec_token={token}&xsec_source=pc_search")
    canonical = f"https://www.xiaohongshu.com/explore/{note_id}" if note_id else link
    return CollectItem(
        title=str(note.get("title") or "").strip(),
        # 去重键要稳定：xsec_token 会过期，不带进 url
        url=canonical,
        author=str(author.get("name") or ""),
        cover_url=str(note.get("cover") or ""),
        likes=count(note.get("liked")),
        comments=count(note.get("comments")),
        shares=count(note.get("shares")),
        original_url=link or canonical,
    )


def _passes(item: CollectItem, thresholds: dict[str, Any]) -> bool:
    for key in ("likes", "comments", "shares"):
        try:
            threshold = int(thresholds.get(key) or 0)
        except (TypeError, ValueError):
            threshold = 0
        if threshold > 0 and getattr(item, key) < threshold:
            return False
    return True


def _type_ok(conds: dict[str, Any], note: dict[str, Any]) -> bool:
    wanted = str(conds.get("contentType") or "不限")
    kind = str(note.get("type") or "").lower()
    if wanted == "视频笔记":
        return kind == "video"
    if wanted == "普通笔记":
        return kind != "video"
    return True


def _publish_ok(conds: dict[str, Any], item: CollectItem) -> bool:
    days = PUBLISH_DAYS.get(str(conds.get("publishTime") or "不限"))
    if not days or item.publish_at is None:
        return True
    return item.publish_at >= utcnow() - timedelta(days=days)


def _detail(base_url: str, note: dict[str, Any], account_id: str) -> dict[str, Any] | None:
    note_id = str(note.get("id") or "").strip()
    token = str(note.get("xsec_token") or "").strip()
    if not note_id or not token:
        return None
    time.sleep(DETAIL_INTERVAL)
    try:
        payload = _get(base_url, "/api/search/note", {
            "note_id": note_id, "xsec_token": token, "account_id": account_id,
        })
    except CustomError:
        # 详情失败不中断本页：保留搜索层字段
        return None
    detail = payload.get("detail")
    return detail if isinstance(detail, dict) else payload


def _apply_detail(item: CollectItem, detail: dict[str, Any]) -> None:
    item.content = str(detail.get("desc") or "").strip()
    title = str(detail.get("title") or "").strip()
    if title:
        item.title = title
    author = detail.get("author") or {}
    name = str(author.get("name") or "").strip()
    if name:
        item.author = name
    try:
        moment = int(detail.get("time") or 0)
    except (TypeError, ValueError):
        moment = 0
    if moment > 0:
        item.publish_at = datetime.fromtimestamp(moment / 1000, tz=timezone.utc).replace(tzinfo=None)


def search_page(
    base_url: str,
    conds: dict[str, Any],
    state: dict[str, Any],
    thresholds: dict[str, Any],
    account_id: str = "",
) -> PageResult:
    """@doc REQ-014：翻一页搜索结果，达标笔记取详情；未达标笔记原样返回由批次计数。"""
    keyword = str(state.get("keyword") or "").strip()
    page = int(state.get("page") or 1)
    if page > MAX_PAGE:
        return PageResult(state=dict(state))
    if page > 1:
        time.sleep(PAGE_INTERVAL)
    payload = _get(base_url, "/api/search/notes", {
        "keyword": keyword,
        "sort": SORTS.get(str(conds.get("sort") or ""), 0),
        "page": page,
        "search_id": state.get("search_id"),
        "account_id": account_id,
        "min_liked": int(thresholds.get("likes") or 0),
        "min_comments": int(thresholds.get("comments") or 0),
    })
    items: list[CollectItem] = []
    for note in payload.get("notes") or []:
        if not isinstance(note, dict):
            continue
        item = _to_item(note)
        if item is None or not _type_ok(conds, note):
            continue
        if _passes(item, thresholds):
            detail = _detail(base_url, note, account_id)
            if detail:
                _apply_detail(item, detail)
            if not _publish_ok(conds, item):
                continue
        items.append(item)
    return PageResult(
        items=items,
        has_more=bool(payload.get("has_more")) and page < MAX_PAGE,
        state={
            "keyword": keyword,
            "page": page + 1,
            "search_id": payload.get("search_id") or state.get("search_id"),
        },
    )


def check_service(config: dict[str, Any]) -> tuple[str, str]:
    """@doc REQ-014：测试连接只查账号是否可用，接口不返回 Cookie。"""
    base_url = str(config.get("baseUrl") or "").strip() or DEFAULT_BASE_URL
    payload = _get(base_url, "/api/accounts", {})
    accounts = [row for row in payload.get("accounts") or [] if isinstance(row, dict)]
    if not accounts:
        return "本地服务尚无账号，请先在采集服务里添加账号", "down"
    wanted = str(config.get("accountId") or "").strip()
    target = next((row for row in accounts if wanted and str(row.get("id")) == wanted), None)
    if wanted and target is None:
        return "配置的账号不存在或已移除", "down"
    if target is None:
        target = next((row for row in accounts if row.get("active")), None) or accounts[0]
    reason = str(target.get("error") or "").strip()
    if reason:
        return f"账号会话异常：{reason}", "down"
    state = "在线" if target.get("online") else "离线"
    return f"本地服务可用，账号 {target.get('name') or target.get('id')} {state}", "ok"
