"""@doc REQ-013 R7-R13/R19：批次后台执行——真实采集、落审核项、跑 AI 初筛。"""

from __future__ import annotations

import json
import re
import threading
from copy import deepcopy
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import match_rules, xhs_custom
from app.core.collector import (
    CollectItem,
    build_params,
    fetch_payload,
    parse_page,
    url_hash,
)
from app.core.config import settings
from app.core.db import SessionLocal, utcnow
from app.core.screening import load_model_config, model_snap, prompt_version, screen
from app.core.search_catalog import CHANNELS
from app.core.security import decrypt_secret, encrypt_secret
from app.models.batch import CollectBatch
from app.models.job import CollectJob
from app.models.material import Material
from app.models.review import ReviewItem
from app.models.tool import Tool

DEFAULT_BASE_URL = "https://api.tikhub.io"
_PUBLISH_DAYS_RE = re.compile(r"近\s*(\d+)\s*天")
_BATCH_GUARDS = tuple(threading.RLock() for _ in range(64))
_RUNNERS_LOCK = threading.Lock()
_RUNNERS: dict[int, bool] = {}


class _ModelSnapshotError(RuntimeError):
    pass


class _PauseRequested(Exception):
    pass


def batch_guard(batch_id: int):
    return _BATCH_GUARDS[batch_id % len(_BATCH_GUARDS)]


def _claim_batch(batch_id: int) -> bool:
    with _RUNNERS_LOCK:
        if batch_id in _RUNNERS:
            _RUNNERS[batch_id] = True
            return False
        _RUNNERS[batch_id] = False
        return True


def start_batch(batch_id: int) -> None:
    """@doc REQ-013 R7：建好批次后立即在后台线程执行。"""
    if not _claim_batch(batch_id):
        return
    try:
        threading.Thread(
            target=_drain_batch, args=(batch_id,), name=f"batch-{batch_id}", daemon=True
        ).start()
    except Exception:
        with _RUNNERS_LOCK:
            _RUNNERS.pop(batch_id, None)
        with SessionLocal() as db:
            _fail_batch(db, batch_id, RuntimeError())


def run_batch(batch_id: int) -> None:
    """@doc REQ-013 R7：同步执行体，测试直接调用它。"""
    if _claim_batch(batch_id):
        _drain_batch(batch_id)


def _drain_batch(batch_id: int) -> None:
    try:
        while True:
            with SessionLocal() as db:
                try:
                    _run(db, batch_id)
                except Exception as exc:
                    db.rollback()
                    _fail_batch(db, batch_id, exc)
            with _RUNNERS_LOCK:
                if _RUNNERS[batch_id]:
                    _RUNNERS[batch_id] = False
                else:
                    del _RUNNERS[batch_id]
                    return
    except BaseException:
        with _RUNNERS_LOCK:
            _RUNNERS.pop(batch_id, None)
        raise


def _run(db: Session, batch_id: int) -> None:
    with batch_guard(batch_id):
        batch = db.get(CollectBatch, batch_id)
        if batch is None or batch.status != "running":
            return
        batch.started_at = batch.started_at or utcnow()
        job = _ensure_job(db, batch)
        cfg, cfg_error = _batch_model(db, batch, job)
        job.status = "running"
        job.started_at = job.started_at or utcnow()
        if cfg is not None:
            batch.ai_model_id = cfg["id"]
            batch.ai_model = cfg["name"]
            batch.prompt_version = prompt_version(cfg["prompt"])
        db.commit()

    try:
        error = _collect(db, batch, job)
        if _status(db, batch.id) != "running":
            raise _PauseRequested()
        _screen_pending(db, batch, cfg, cfg_error)
        _finalize(db, batch, job, error)
    except _PauseRequested:
        _pause_job(db, job)


def _new_diagnostics(batch: CollectBatch, job: CollectJob) -> dict:
    conds = batch.conds if isinstance(batch.conds, dict) else {}
    keywords = [part.strip() for part in str(conds.get("keyword") or "").split("||") if part.strip()]
    counters = ("requestedPages", "parsed", "processed", "filtered", "deduplicated", "inserted")
    # @doc REQ-032 R9：只有配置了匹配规则的批次才带 ruleMissed 计数，无规则的批次结构不变
    if isinstance(conds.get(match_rules.RULES_KEY), list) and conds[match_rules.RULES_KEY]:
        counters = counters + ("ruleMissed",)
    return {
        "version": 1,
        "pageLimit": settings.COLLECT_MAX_PAGES,
        "completeHistory": not bool(job.started_at or job.total or batch.collected),
        "stopReason": None,
        "targetReached": False,
        "counts": dict.fromkeys(counters, 0),
        "keywords": [
            {"keyword": keyword, "stopReason": None, "counts": dict.fromkeys(counters, 0),
             "state": {"keyword": keyword}, "seenCursors": []}
            for keyword in keywords
        ],
    }


def _batch_model(db: Session, batch: CollectBatch, job: CollectJob) -> tuple[dict | None, str]:
    diagnostics = deepcopy(job.diagnostics) if job.diagnostics else _new_diagnostics(batch, job)
    if "_modelSnapshot" in diagnostics:
        try:
            snapshot = json.loads(decrypt_secret(diagnostics["_modelSnapshot"]))
            cfg, error = snapshot["config"], snapshot["error"]
            if snapshot["version"] != 1 or not isinstance(error, str):
                raise ValueError()
            if cfg is not None:
                if not isinstance(cfg, dict) or not isinstance(cfg["id"], int):
                    raise ValueError()
                if not all(isinstance(cfg[key], str) and cfg[key] for key in ("name", "base_url", "model_name", "api_key", "prompt")):
                    raise ValueError()
                if not isinstance(cfg["params"], dict):
                    raise ValueError()
            return cfg, error
        except Exception:
            raise _ModelSnapshotError("批次模型快照无法读取，已停止；不会改用当前模型") from None
    if job.diagnostics or job.started_at or job.total or batch.collected or batch.ai_model_id or _collected(db, batch.id):
        raise _ModelSnapshotError("历史批次缺少模型快照，无法安全续采；请新建批次")
    cfg, error = load_model_config(db)
    try:
        diagnostics["_modelSnapshot"] = encrypt_secret(json.dumps(
            {"version": 1, "config": cfg, "error": error}, ensure_ascii=False
        ))
    except Exception:
        raise _ModelSnapshotError("批次模型快照无法加密，已停止；请检查加密配置") from None
    job.diagnostics = diagnostics
    return cfg, error


def _fail_batch(db: Session, batch_id: int, exc: Exception) -> None:
    with batch_guard(batch_id):
        db.rollback()
        batch = db.get(CollectBatch, batch_id, populate_existing=True)
        if batch is None or batch.status not in ("running", "paused"):
            return
        job = _ensure_job(db, batch)
        diagnostics = deepcopy(job.diagnostics) if isinstance(job.diagnostics, dict) else _new_diagnostics(batch, job)
        reason = "model_snapshot_error" if isinstance(exc, _ModelSnapshotError) else "worker_error"
        error = str(exc) if isinstance(exc, _ModelSnapshotError) else "批次执行异常，已停止且未自动重试"
        diagnostics["stopReason"] = reason
        entries = diagnostics.get("keywords")
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict) and entry.get("stopReason") in (None, "paused"):
                entry["stopReason"] = reason
                break
        job.diagnostics = diagnostics
        _finish(db, batch, job, error)


def _ensure_job(db: Session, batch: CollectBatch) -> CollectJob:
    job = db.scalar(
        select(CollectJob).where(
            CollectJob.batch_id == batch.id, CollectJob.channel == batch.platform
        )
    )
    if job is None:
        job = CollectJob(batch_id=batch.id, channel=batch.platform, status="pending")
        db.add(job)
        db.flush()
    return job


def _status(db: Session, batch_id: int) -> str | None:
    with batch_guard(batch_id):
        db.commit()
        status = db.scalar(select(CollectBatch.status).where(CollectBatch.id == batch_id))
        db.commit()
        return status


def _collected(db: Session, batch_id: int) -> int:
    return int(
        db.scalar(
            select(func.count(ReviewItem.id)).where(ReviewItem.batch_id == batch_id)
        )
        or 0
    )


def _collect(db: Session, batch: CollectBatch, job: CollectJob) -> str:
    """@doc REQ-013 R8-R12：逐关键词翻页采集，凑满 total 即停；失败返回原因。"""
    tool = db.get(Tool, batch.tool_id) if batch.tool_id else None
    config = tool.config if tool is not None and isinstance(tool.config, dict) else {}
    base_url = str(config.get("baseUrl") or "").strip() or DEFAULT_BASE_URL
    custom = tool is not None and tool.kind == "xhs_custom"
    custom_base = str(config.get("baseUrl") or "").strip() or xhs_custom.DEFAULT_BASE_URL
    endpoint = batch.endpoint or CHANNELS[batch.platform]["endpoint"]
    conds = batch.conds if isinstance(batch.conds, dict) else {}
    keywords = [part.strip() for part in str(conds.get("keyword") or "").split("||") if part.strip()]
    rules = conds.get(match_rules.RULES_KEY)
    diagnostics = deepcopy(job.diagnostics)
    diagnostics["stopReason"] = None
    job.error = None
    _save_diagnostics(db, job, diagnostics)
    if not keywords:
        diagnostics["stopReason"] = "parse_error"
        _save_diagnostics(db, job, diagnostics)
        return "缺少关键词"

    target = max(1, int(batch.total or 0))
    collected = _collected(db, batch.id)
    batch.collected = collected
    job.collected = collected
    for entry in diagnostics["keywords"]:
        if collected >= target:
            break
        if entry["stopReason"] not in (None, "paused"):
            continue
        entry["stopReason"] = None
        state = entry["state"]
        while True:
            with batch_guard(batch.id):
                if _status(db, batch.id) != "running":
                    entry["stopReason"] = "paused"
                    diagnostics["stopReason"] = "paused"
                    _save_diagnostics(db, job, diagnostics)
                    raise _PauseRequested()
                if entry["counts"]["requestedPages"] >= diagnostics["pageLimit"]:
                    entry["stopReason"] = "page_cap"
                    break
                if not custom and not (settings.TIKHUB_API_KEY or "").strip():
                    entry["stopReason"] = "upstream_error"
                    entry["error"] = "未配置 TIKHUB_API_KEY"
                    break
                _count(diagnostics, entry, "requestedPages")
                _save_diagnostics(db, job, diagnostics)
            if custom:
                # @doc REQ-014：自定义工具走本机采集服务，账号由该服务维护
                try:
                    page = xhs_custom.search_page(
                        custom_base, conds, state,
                        batch.filters if isinstance(batch.filters, dict) else {},
                        str(config.get("accountId") or "").strip(),
                    )
                except xhs_custom.CustomError as exc:
                    entry["stopReason"] = "upstream_error"
                    entry["error"] = str(exc)[:255]
                    break
            else:
                payload, error = fetch_payload(
                    base_url, settings.TIKHUB_API_KEY, endpoint, build_params(batch.platform, conds, state)
                )
                if error:
                    entry["stopReason"] = "upstream_error"
                    entry["error"] = error[:255]
                    break
                try:
                    page = parse_page(batch.platform, payload or {}, state)
                except (ValueError, TypeError, OverflowError) as exc:
                    entry["stopReason"] = "parse_error"
                    entry["error"] = str(exc)[:255]
                    break
            _count(diagnostics, entry, "parsed", len(page.items))
            for item in page.items:
                with batch_guard(batch.id):
                    if _status(db, batch.id) != "running":
                        entry["stopReason"] = "paused"
                        diagnostics["stopReason"] = "paused"
                        _save_diagnostics(db, job, diagnostics)
                        raise _PauseRequested()
                    if collected >= target:
                        break
                    _count(diagnostics, entry, "processed")
                    job.total = (job.total or 0) + 1
                    if not _passes_filter(batch.filters if isinstance(batch.filters, dict) else {}, item):
                        _count(diagnostics, entry, "filtered")
                    elif not match_rules.rules_hit(rules, item.title, item.content):
                        # @doc REQ-032 R8/R9：拿到标题与正文后再判定，不新增请求
                        _count(diagnostics, entry, "ruleMissed")
                    elif _insert_item(db, batch, item):
                        _count(diagnostics, entry, "inserted")
                        collected += 1
                        batch.collected = collected
                        job.collected = collected
                    else:
                        _count(diagnostics, entry, "deduplicated")
                    _save_diagnostics(db, job, diagnostics)
            if collected >= target:
                entry["stopReason"] = "target_reached"
                break
            if not page.has_more:
                entry["stopReason"] = "upstream_exhausted"
                break
            next_state = {**page.state, "keyword": entry["keyword"]}
            if custom:
                current = str(state.get("page") or 1)
                following = str(next_state.get("page") or 1)
            else:
                current = _cursor_key(batch.platform, conds, state)
                following = _cursor_key(batch.platform, conds, next_state)
            if (following == current or following in entry["seenCursors"]
                    or (batch.platform == "douyin" and int(following) <= int(current))):
                entry["stopReason"] = "cursor_stalled"
                break
            entry["seenCursors"].append(current)
            state = next_state
            entry["state"] = state
            _save_diagnostics(db, job, diagnostics)
        _save_diagnostics(db, job, diagnostics)
        if entry["stopReason"] in ("parse_error", "upstream_error"):
            break
    diagnostics["targetReached"] = collected >= target
    reason = _collection_stop_reason(diagnostics)
    diagnostics["stopReason"] = reason
    _save_diagnostics(db, job, diagnostics)
    if reason in ("target_reached", "upstream_exhausted"):
        return ""
    return next((entry["error"] for entry in diagnostics["keywords"] if entry.get("error")),
                "未达采集上限：分页游标未推进或循环" if reason == "cursor_stalled" else "未达采集上限：达到每关键词请求页数预算")


def _collection_stop_reason(diagnostics: dict) -> str:
    if diagnostics["targetReached"]:
        return "target_reached"
    reasons = {entry["stopReason"] for entry in diagnostics["keywords"]}
    if not reasons:
        return "parse_error"
    return next(
        (value for value in ("parse_error", "upstream_error", "cursor_stalled", "page_cap") if value in reasons),
        "upstream_exhausted",
    )


def _count(diagnostics: dict, entry: dict, key: str, amount: int = 1) -> None:
    for counts in (diagnostics["counts"], entry["counts"]):
        counts[key] = counts.get(key, 0) + amount


def _save_diagnostics(db: Session, job: CollectJob, diagnostics: dict) -> None:
    with batch_guard(job.batch_id):
        status = db.scalar(select(CollectBatch.status).where(CollectBatch.id == job.batch_id).with_for_update())
        saved = deepcopy(diagnostics)
        if status == "paused":
            saved["stopReason"] = "paused"
        job.status = status
        job.diagnostics = saved
        db.commit()


def _cursor_key(platform: str, conds: dict, state: dict) -> str:
    params = build_params(platform, conds, state)
    key = "cursor" if platform in ("douyin", "wx") else ("page" if platform in ("xhs", "bili", "weibo") else "offset")
    return str(params.get(key))


def _pause_job(db: Session, job: CollectJob) -> None:
    with batch_guard(job.batch_id):
        status = _status(db, job.batch_id)
        if status != "paused":
            return
        db.refresh(job)
        job.status = "paused"
        if job.diagnostics:
            diagnostics = deepcopy(job.diagnostics)
            diagnostics["stopReason"] = "paused"
            job.diagnostics = diagnostics
        db.commit()


def _passes_filter(filters: dict[str, Any], item: CollectItem) -> bool:
    """@doc REQ-013 R11：预设的点赞、播放、赞同阈值与「近 N 天」在采集端过滤。"""
    for key in ('likes', 'comments', 'shares', 'views', 'upvotes'):
        try:
            threshold = int(filters.get(key) or 0)
        except (TypeError, ValueError):
            threshold = 0
        if threshold > 0 and getattr(item, key) < threshold:
            return False
    match = _PUBLISH_DAYS_RE.search(str(filters.get("publish") or ""))
    if match and item.publish_at is not None:
        if item.publish_at < utcnow() - timedelta(days=int(match.group(1))):
            return False
    return True


def _refresh_token_url(db: Session, platform: str, item: CollectItem) -> None:
    """@doc REQ-014：同一条笔记再次采到时，把已存链接刷成带最新 xsec_token 的原文链接。"""
    link = item.original_url
    if not link or "xsec_token=" not in link:
        return
    record = db.scalar(
        select(ReviewItem).where(
            ReviewItem.platform == platform, ReviewItem.url_hash == url_hash(platform, item.url)
        )
    )
    old_urls = {item.url}
    if record is not None:
        old_urls.add(record.url)
        record.url = link
    for material in db.scalars(
        select(Material).where(Material.platform == platform, Material.url.in_(old_urls))
    ).all():
        material.url = link
    db.commit()


def _insert_item(db: Session, batch: CollectBatch, item: CollectItem) -> bool:
    """@doc REQ-013 R10：同平台同 url 已存在则跳过，不新增审核项。"""
    digest = url_hash(batch.platform, item.url)
    exists = db.scalar(
        select(ReviewItem.id).where(
            ReviewItem.platform == batch.platform, ReviewItem.url_hash == digest
        )
    )
    if exists:
        _refresh_token_url(db, batch.platform, item)
        return False
    stored_url = item.original_url or item.url
    if db.scalar(
        select(Material.id).where(
            Material.platform == batch.platform, Material.url.in_([item.url, stored_url])
        )
    ):
        _refresh_token_url(db, batch.platform, item)
        return False
    record = ReviewItem(
        batch_id=batch.id,
        preset_id=batch.preset_id,
        platform=batch.platform,
        content_type=batch.content_type or "article",
        title=item.title,
        author=item.author or None,
        cover_url=item.cover_url or None,
        content=item.content or None,
        url=stored_url,
        url_hash=digest,
        stats_likes=item.likes,
        stats_comments=item.comments,
        stats_shares=item.shares,
        stats_views=item.views,
        stats_upvotes=item.upvotes,
        publish_at=item.publish_at,
    )
    try:
        with db.begin_nested():
            db.add(record)
            db.flush()
    except IntegrityError as exc:
        original = exc.orig
        sqlite_duplicate = (
            getattr(original, "sqlite_errorcode", None) == 2067
            and "UNIQUE constraint failed: review_items.platform, review_items.url_hash" in str(original)
        )
        mysql_duplicate = (
            getattr(original, "args", (None,))[0] == 1062
            and "uq_review_platform_url" in str(original)
        )
        if not (sqlite_duplicate or mysql_duplicate):
            raise
        return False
    return True


def _screen_pending(
    db: Session, batch: CollectBatch, cfg: dict[str, Any] | None, cfg_error: str
) -> None:
    """@doc REQ-013 R14/R19：同批次统一模型与提示词；模型不可用时标 timeout，不阻塞人工。"""
    items = db.scalars(
        select(ReviewItem).where(
            ReviewItem.batch_id == batch.id, ReviewItem.ai_status == "pending"
        )
    ).all()
    if not items:
        return
    if cfg is None:
        for item in items:
            with batch_guard(batch.id):
                if _status(db, batch.id) != "running":
                    raise _PauseRequested()
                item.ai_status = "timeout"
                item.ai_reason = cfg_error
                item.ai_run_at = utcnow()
                db.commit()
        return
    snap = model_snap(cfg)
    for item in items:
        if _status(db, batch.id) != "running":
            raise _PauseRequested()
        result = screen(cfg, item.title, item.author or "", item.content or "")
        with batch_guard(batch.id):
            item.ai_status = result.status
            item.ai_score = result.score
            item.ai_reason = result.reason
            item.ai_suggested_tags = result.tags
            item.ai_model_id = cfg["id"]
            item.ai_model_snap = result.snap or snap
            item.ai_run_at = utcnow()
            db.commit()


def _finalize(db: Session, batch: CollectBatch, job: CollectJob, error: str) -> None:
    """@doc REQ-013 R12：一条没采到标 failed，采到部分标 partial_done，否则 done。"""
    with batch_guard(batch.id):
        if _status(db, batch.id) != "running":
            raise _PauseRequested()
        db.refresh(job)
        if job.diagnostics:
            diagnostics = deepcopy(job.diagnostics)
            diagnostics["stopReason"] = _collection_stop_reason(diagnostics)
            job.diagnostics = diagnostics
        _finish(db, batch, job, error)


def _finish(db: Session, batch: CollectBatch, job: CollectJob, error: str) -> None:
    collected = _collected(db, batch.id)
    batch.collected = collected
    batch.status = "partial_done" if error and collected > 0 else ("failed" if error else "done")
    batch.error = error[:255] or None
    batch.finished_at = utcnow()
    started = batch.started_at or batch.finished_at
    batch.duration = max(0, int((batch.finished_at - started).total_seconds()))
    job.status = batch.status
    job.collected = collected
    job.error = error[:255] or None
    job.finished_at = utcnow()
    db.commit()
