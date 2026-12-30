"""@doc REQ-035：自定义小红书工具，直接调用第三方网关的搜索与笔记详情接口。

凭据只从环境变量 XHS_API_KEY 读取；请求不传 account_id，账号由网关从「采集」分类的
可用账号里随机挑选，本模块不请求也不保存任何登录凭据。
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.core import call_log
from app.core.collector import CollectItem, PageResult
from app.core.config import settings
from app.core.db import utcnow

DEFAULT_BASE_URL = "https://internal-api.retens.cn"
SEARCH_PATH = "/api/xhs/search/notes"
DETAIL_PATH = "/api/xhs/notes/detail"
CHANNELS_PATH = "/api/xhs/home/channels"
# 网关读接口自身超时为连接 2s、读取 10s，本端留出余量，避免早于网关断开
TIMEOUT = httpx.Timeout(connect=5.0, read=20.0, write=10.0, pool=5.0)
PAGE_INTERVAL = 4.0
DETAIL_INTERVAL = 2.0
RETRY_INTERVAL = 15.0
MAX_PAGE = 50
SORTS = {
    "general": 0,
    "time_descending": 1,
    "popularity_descending": 2,
    "comment_descending": 3,
    "collect_descending": 4,
}
NOTE_TYPES = {"视频笔记": 1, "普通笔记": 2}
NOTE_TIMES = {"一天内": 1, "一周内": 2, "半年内": 3}
PUBLISH_DAYS = {"一天内": 1, "一周内": 7, "半年内": 183}
# 文档要求被风控拦截后降低频率重试；只对搜索页重试一次
RETRY_CODES = ("upstream_risk_control",)
_COUNT_RE = re.compile(r"\d+(?:\.\d+)?")
_ERRORS = {
    "validation_failed": "第三方网关判定请求参数不合法",
    "unauthorized": "第三方网关凭据缺失或已失效，请检查 XHS_API_KEY",
    "forbidden": "第三方网关凭据无权访问该接口",
    "no_account": "第三方网关没有可用的采集账号",
    "unknown_account": "第三方网关账号不存在",
    "note_not_found": "笔记不存在、已删除或链接已失效",
    "account_blocked": "第三方网关账号已被风控限制，需管理员重新导入凭据",
    "account_disabled": "第三方网关账号已停用",
    "proxy_expired": "第三方网关账号绑定的代理已过期",
    "proxy_unavailable": "第三方网关账号绑定的代理不可达",
    "upstream_error": "第三方网关上游响应异常",
    "upstream_risk_control": "请求被小红书风控拦截，请降低频率后重试",
    "upstream_not_ready": "第三方网关上游未就绪",
    "upstream_timeout": "第三方网关上游读取超时",
}


class CustomError(RuntimeError):
    def __init__(self, message: str, code: str = "") -> None:
        super().__init__(message)
        self.code = code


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


def _api_key() -> str:
    return (settings.XHS_API_KEY or "").strip()


def _note_id(link: str) -> str:
    """@doc REQ-036 R5：详情请求摘要只取 note_id，不带 xsec_token。"""
    return str(link or "").split("?")[0].rstrip("/").rsplit("/", 1)[-1]


def _body_text(response: Any, payload: Any) -> str:
    """@doc REQ-036 R3：上游报错取响应体片段，取不到 JSON 时退化为原始文本。"""
    if payload is not None:
        return call_log.compact(payload)
    return str(getattr(response, "text", "") or "")


def _summary(action: str, payload: dict[str, Any]) -> str:
    """@doc REQ-036 R4：成功记录结果摘要。"""
    if action == "search":
        notes = payload.get("notes")
        total = len(notes) if isinstance(notes, list) else 0
        return f"返回 {total} 条笔记，has_more={'是' if payload.get('has_more') else '否'}"
    if action == "detail":
        note = payload.get("note")
        kind = str(note.get("type") or "") if isinstance(note, dict) else ""
        return f"笔记类型 {kind or '未知'}"
    if action == "probe":
        channels = payload.get("channels")
        return f"首页频道 {len(channels) if isinstance(channels, list) else 0} 个"
    return "调用成功"


def _record(
    action: str,
    path: str,
    request: Any,
    started: float,
    *,
    ok: bool,
    message: str,
    http_status: int | None = None,
    upstream_code: str | None = None,
    upstream_error: str | None = None,
) -> None:
    call_log.record(
        source="xhs_custom",
        action=action,
        target=path,
        request=request,
        ok=ok,
        http_status=http_status,
        upstream_code=upstream_code,
        message=message,
        upstream_error=upstream_error,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )


def _request(
    method: str,
    base_url: str,
    path: str,
    *,
    action: str = "",
    request: Any = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """@doc REQ-035/REQ-036：带 Bearer 调网关并映射错误码；每次调用写一条日志。"""
    key = _api_key()
    if not key:
        raise CustomError("未配置 XHS_API_KEY，未发起请求")
    url = f"{base_url.rstrip('/')}{path}"
    started = time.perf_counter()
    try:
        response = httpx.request(
            method, url, headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT, **kwargs
        )
    except httpx.RequestError as exc:
        reason = f"第三方网关不可达（{exc.__class__.__name__}）"
        _record(
            action, path, request, started, ok=False, message=reason,
            upstream_error=f"{exc.__class__.__name__}: {exc}",
        )
        raise CustomError(reason) from exc
    status = response.status_code
    try:
        payload = response.json()
    except ValueError as exc:
        reason = f"第三方网关返回的不是 JSON（HTTP {status}）"
        _record(
            action, path, request, started, ok=False, message=reason,
            http_status=status, upstream_error=_body_text(response, None),
        )
        raise CustomError(reason) from exc
    if not isinstance(payload, dict):
        reason = "第三方网关返回结构异常"
        _record(
            action, path, request, started, ok=False, message=reason,
            http_status=status, upstream_error=_body_text(response, payload),
        )
        raise CustomError(reason)
    if status == 200 and payload.get("success") is True:
        _record(
            action, path, request, started, ok=True, message=_summary(action, payload),
            http_status=status,
        )
        return payload
    code = str(payload.get("code") or "").strip()
    reason = _ERRORS.get(code)
    if reason is None:
        reason = f"第三方网关返回 HTTP {status}" + (f"（{code}）" if code else "")
    _record(
        action, path, request, started, ok=False, message=reason,
        http_status=status, upstream_code=code or None,
        upstream_error=_body_text(response, payload),
    )
    raise CustomError(reason, code)


def _to_item(note: dict[str, Any]) -> CollectItem | None:
    note_id = str(note.get("note_id") or "").strip()
    if not note_id:
        return None
    canonical = f"https://www.xiaohongshu.com/explore/{note_id}"
    token = str(note.get("xsec_token") or "").strip()
    link = f"{canonical}?xsec_token={token}&xsec_source=pc_search" if token else canonical
    user = note.get("user") or {}
    return CollectItem(
        title=str(note.get("title") or "").strip(),
        # 去重键要稳定：xsec_token 会过期，不带进 url
        url=canonical,
        author=str(user.get("nickname") or "").strip(),
        cover_url=str(note.get("cover_url") or ""),
        likes=count(note.get("liked_count")),
        original_url=link,
    )


def _likes_ok(item: CollectItem, thresholds: dict[str, Any]) -> bool:
    """搜索层只有点赞数，评论与转发阈值等详情回来后由批次筛选判定。"""
    try:
        threshold = int(thresholds.get("likes") or 0)
    except (TypeError, ValueError):
        threshold = 0
    return threshold <= 0 or item.likes >= threshold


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


def _detail(base_url: str, link: str) -> dict[str, Any] | None:
    if "xsec_token=" not in link:
        return None
    time.sleep(DETAIL_INTERVAL)
    try:
        payload = _request(
            "POST", base_url, DETAIL_PATH,
            action="detail", request=_note_id(link), json={"url": link},
        )
    except CustomError:
        # 详情失败不中断本页：保留搜索层字段
        return None
    note = payload.get("note")
    return note if isinstance(note, dict) else None


def _apply_detail(item: CollectItem, detail: dict[str, Any]) -> None:
    item.content = str(detail.get("desc") or "").strip()
    title = str(detail.get("title") or "").strip()
    if title:
        item.title = title
    author = detail.get("author") or {}
    name = str(author.get("nickname") or "").strip()
    if name:
        item.author = name
    interact = detail.get("interact") or {}
    for field, key in (
        ("likes", "liked_count"),
        ("comments", "comment_count"),
        ("shares", "share_count"),
    ):
        value = interact.get(key)
        if value not in (None, ""):
            setattr(item, field, count(value))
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
) -> PageResult:
    """@doc REQ-035：翻一页搜索结果；类型与点赞达标的笔记取详情，未达标笔记原样返回由批次计数。"""
    keyword = str(state.get("keyword") or "").strip()
    page = int(state.get("page") or 1)
    if page > MAX_PAGE:
        return PageResult(state=dict(state))
    if page > 1:
        time.sleep(PAGE_INTERVAL)
    body: dict[str, Any] = {
        "keyword": keyword,
        "page": page,
        "sort": SORTS.get(str(conds.get("sort") or ""), 0),
        "note_type": NOTE_TYPES.get(str(conds.get("contentType") or ""), 0),
        "note_time": NOTE_TIMES.get(str(conds.get("publishTime") or ""), 0),
    }
    search_id = str(state.get("search_id") or "").strip()
    if search_id:
        body["search_id"] = search_id
    summary = {"keyword": keyword, "page": page}
    try:
        payload = _request(
            "POST", base_url, SEARCH_PATH, action="search", request=summary, json=body
        )
    except CustomError as exc:
        if exc.code not in RETRY_CODES:
            raise
        time.sleep(RETRY_INTERVAL)
        payload = _request(
            "POST", base_url, SEARCH_PATH, action="search", request=summary, json=body
        )
    items: list[CollectItem] = []
    for note in payload.get("notes") or []:
        if not isinstance(note, dict):
            continue
        item = _to_item(note)
        if item is None or not _type_ok(conds, note):
            continue
        if _likes_ok(item, thresholds):
            detail = _detail(base_url, item.original_url)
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
    """@doc REQ-035：测试连接只验证网关凭据与采集账号可用性，不取回任何登录凭据。"""
    if not _api_key():
        return "未配置 XHS_API_KEY，未发起请求", "down"
    base_url = str(config.get("baseUrl") or "").strip() or DEFAULT_BASE_URL
    try:
        payload = _request("GET", base_url, CHANNELS_PATH, action="probe", request="首页频道")
    except CustomError as exc:
        return str(exc), "down"
    channels = payload.get("channels")
    total = len(channels) if isinstance(channels, list) else 0
    account = str(payload.get("account_id") or "").strip()
    return f"第三方网关可用，采集账号 {account or '随机'} 正常，首页频道 {total} 个", "ok"
