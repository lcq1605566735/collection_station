"""新建采集与采集批次：统一查询条件目录、批次落库、列表、详情、暂停、继续与删除（api.md 第 6 节）。

@doc REQ-008：向导列出全部统一条件，渠道接口不支持的禁用；采集内容类型由工具决定。
@doc REQ-013 R7/R13：批次建好立即在后台线程真实采集，列表、详情、暂停、继续在本文件实现。
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import search_catalog
from app.core.db import get_db, utcnow
from app.core.deps import require_perm
from app.core.responses import fail, ok
from app.core.worker import batch_guard, start_batch
from app.models.batch import CollectBatch
from app.models.job import CollectJob
from app.models.model import Model
from app.models.platform import Platform
from app.models.review import ReviewItem
from app.models.tool import Tool
from app.models.user import User
from app.routers.review import item_out

router = APIRouter(tags=["collect"])

BATCH_STATUSES = ("running", "paused", "done", "partial_done", "failed")


class EngagementFilters(BaseModel, extra='forbid'):
    likes: int = Field(default=0, strict=True, ge=0)
    comments: int = Field(default=0, strict=True, ge=0)
    shares: int = Field(default=0, strict=True, ge=0)


class BatchIn(BaseModel):
    filters: EngagementFilters | None = None
    channel: str
    tool: int
    conds: dict[str, Any] = Field(default_factory=dict)
    limit: int = 20
    name: str | None = None
    mode: str = "api"


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _channel_out(db: Session, platform: str) -> dict[str, Any]:
    spec = search_catalog.CHANNELS[platform]
    record = db.get(Platform, platform)
    return {
        "platform": platform,
        "name": record.name if record else platform,
        "endpoint": spec["endpoint"],
        "keywordParam": spec["keywordParam"],
        "pagination": spec["pagination"],
        "contentTypes": search_catalog.content_type_options(
            list(record.kinds or []) if record else []
        ),
    }


def diagnostics_out(job: CollectJob | None) -> dict[str, Any] | None:
    data = job.diagnostics if job else None
    if not isinstance(data, dict):
        return None
    return {
        **{key: data.get(key) for key in ("version", "pageLimit", "completeHistory", "stopReason", "targetReached", "counts")},
        "keywords": [
            {key: entry.get(key) for key in ("keyword", "stopReason", "counts")}
            for entry in data.get("keywords", [])
        ],
    }


def batch_out(batch: CollectBatch, job: CollectJob | None = None) -> dict[str, Any]:
    return {
        "id": batch.id,
        "name": batch.name,
        "platform": batch.platform,
        "type": batch.content_type,
        "mode": batch.mode,
        "tool": batch.tool_id,
        "toolName": batch.tool_name,
        "endpoint": batch.endpoint,
        "status": batch.status,
        "collected": batch.collected,
        "total": batch.total,
        "startedAt": _iso(batch.started_at),
        "finishedAt": _iso(batch.finished_at),
        "createdAt": _iso(batch.created_at),
        "duration": batch.duration,
        "owner": batch.owner,
        "filters": dict(batch.conds or {}),
        "aiModel": batch.ai_model,
        "promptVersion": batch.prompt_version,
        "presetId": batch.preset_id,
        "error": batch.error,
        "diagnostics": diagnostics_out(job),
    }


def default_conds(platform: str, keyword: str) -> dict[str, Any]:
    """@doc REQ-013 R6：预设执行时按渠道补齐必填条件，其余留空。"""
    conds: dict[str, Any] = {"keyword": keyword}
    for spec in search_catalog.condition_specs(platform):
        # 关键词已经由调用方给定，不能被必填兜底值覆盖
        if not spec.get("required") or spec["key"] == "keyword":
            continue
        options = spec.get("options") or []
        conds[spec["key"]] = options[0]["value"] if options else 20
    return conds


def launch_batch(
    db: Session,
    user: User,
    channel: str,
    tool: Tool,
    conds: dict[str, Any],
    limit: int,
    name: str,
    preset_id: int | None = None,
    filters: dict[str, Any] | None = None,
) -> CollectBatch:
    """@doc REQ-013 R6/R7：落一条待执行批次，调用方 commit 后再 start_batch。"""
    model = db.scalar(select(Model).where(Model.enabled.is_(True)))
    batch = CollectBatch(
        name=name[:128],
        platform=channel,
        content_type=tool.content_type,
        tool_id=tool.id,
        tool_name=tool.name,
        endpoint=("POST /api/xhs/search/notes" if tool.kind == "xhs_custom"
                  else search_catalog.CHANNELS[channel]["endpoint"]),
        mode="api",
        status="running",
        total=limit,
        collected=0,
        conds=conds,
        ai_model=model.name if model else None,
        owner=user.name,
        preset_id=preset_id,
        filters=filters or {},
        started_at=utcnow(),
    )
    db.add(batch)
    db.flush()
    return batch


@router.get("/collect/schema")
def collect_schema(
    platform: str | None = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.view")),
) -> dict:
    if platform is None:
        return ok({"channels": [_channel_out(db, pid) for pid in search_catalog.channel_ids()]})
    if platform not in search_catalog.CHANNELS:
        fail("该渠道没有关键词列表查询接口", status=400)
    payload = _channel_out(db, platform)
    payload["conditions"] = search_catalog.condition_specs(platform)
    return ok(payload)


@router.post("/collect/batches")
def create_batch(
    body: BatchIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("collect.run")),
) -> dict:
    if body.channel not in search_catalog.CHANNELS:
        fail("该渠道没有关键词列表查询接口，无法发起采集", status=400)
    if body.mode != "api":
        fail("本轮仅支持 API 方式采集", status=400)
    if body.limit < 1:
        fail("采集条数上限必须为正整数", status=400)
    tool = db.get(Tool, body.tool)
    if tool is None:
        fail("工具不存在", status=404)
    if tool.platform != body.channel:
        fail("工具未绑定到该渠道", status=400)
    if not tool.enabled:
        fail("工具已停用", status=400)
    if not tool.content_type:
        fail("工具未配置采集内容类型", status=400)
    if tool.content_type == "comment":
        fail("评论采集尚未实现，不能绑定或执行评论工具", status=400)
    try:
        conds = search_catalog.validate_conds(body.channel, body.conds)
    except ValueError as exc:
        fail(str(exc), status=400)
    record = db.get(Platform, body.channel)
    channel_name = record.name if record else body.channel
    name = (body.name or "").strip() or f"{channel_name} · {conds['keyword']}"
    if body.filters is not None and tool.kind != 'xhs_custom':
        fail('互动筛选仅支持自定义小红书工具', status=400)
    batch = launch_batch(db, user, body.channel, tool, conds, body.limit, name,
                         filters=body.filters.model_dump() if body.filters else None)
    db.commit()
    db.refresh(batch)
    start_batch(batch.id)
    return ok(batch_out(batch), "批次已创建并开始采集")


@router.get("/collect/batches")
def list_batches(
    status: str = Query("all"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("batch.view")),
) -> dict:
    if status != "all" and status not in BATCH_STATUSES:
        fail("批次状态不合法", status=400)
    rows = db.execute(
        select(CollectBatch.status, func.count(CollectBatch.id)).group_by(CollectBatch.status)
    ).all()
    counts = {name: 0 for name in BATCH_STATUSES}
    for name, total in rows:
        counts[name] = int(total)
    counts["all"] = sum(counts.values())

    stmt = select(CollectBatch)
    if status != "all":
        stmt = stmt.where(CollectBatch.status == status)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    items = db.scalars(
        stmt.order_by(CollectBatch.created_at.desc(), CollectBatch.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    jobs = db.scalars(select(CollectJob).where(CollectJob.batch_id.in_([item.id for item in items]))).all() if items else []
    by_batch = {(job.batch_id, job.channel): job for job in jobs}
    return ok({"items": [batch_out(item, by_batch.get((item.id, item.platform))) for item in items], "total": total, "counts": counts})


@router.get("/collect/batches/{batch_id}")
def batch_detail(
    batch_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("batch.view")),
) -> dict:
    batch = db.get(CollectBatch, batch_id)
    if batch is None:
        fail("批次不存在", status=404)
    jobs = db.scalars(
        select(CollectJob).where(CollectJob.batch_id == batch_id).order_by(CollectJob.id)
    ).all()
    items = db.scalars(
        select(ReviewItem)
        .where(ReviewItem.batch_id == batch_id)
        .order_by(ReviewItem.id.desc())
    ).all()
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for item in items:
        snap = item.ai_model_snap if isinstance(item.ai_model_snap, dict) else {}
        key = (
            str(snap.get("model") or batch.ai_model or "未记录"),
            str(snap.get("prompt_version") or batch.prompt_version or "-"),
        )
        group = groups.setdefault(
            key,
            {
                "model": key[0],
                "provider": str(snap.get("provider") or ""),
                "promptVersion": key[1],
                "total": 0,
                "pass": 0,
                "fail": 0,
                "timeout": 0,
                "pending": 0,
                "samples": [],
            },
        )
        group["total"] += 1
        if item.ai_status in ("pass", "fail", "timeout"):
            group[item.ai_status] += 1
        else:
            group["pending"] += 1
        if len(group["samples"]) < 3:
            group["samples"].append(item_out(item))
    for group in groups.values():
        screened = group["pass"] + group["fail"]
        group["passRate"] = round(group["pass"] / screened, 3) if screened else None
    return ok(
        {
            "batch": batch_out(batch, next((job for job in jobs if job.channel == batch.platform), None)),
            "progress": {
                "collected": batch.collected,
                "total": batch.total,
                "status": batch.status,
                "duration": batch.duration,
            },
            "jobs": [
                {
                    "id": job.id,
                    "channel": job.channel,
                    "status": job.status,
                    "total": job.total,
                    "collected": job.collected,
                    "error": job.error,
                    "diagnostics": diagnostics_out(job),
                    "startedAt": _iso(job.started_at),
                    "finishedAt": _iso(job.finished_at),
                }
                for job in jobs
            ],
            "ai": list(groups.values()),
        }
    )


@router.post("/collect/batches/{batch_id}/pause")
def pause_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    with batch_guard(batch_id):
        db.rollback()
        batch = db.get(CollectBatch, batch_id, populate_existing=True)
        if batch is None:
            fail("批次不存在", status=404)
        if batch.status != "running":
            fail("只有执行中的批次可以暂停", status=400)
        batch.status = "paused"
        job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch_id, CollectJob.channel == batch.platform).execution_options(populate_existing=True))
        if job:
            job.status = "paused"
            if job.diagnostics:
                job.diagnostics = {**job.diagnostics, "stopReason": "paused"}
        db.commit()
        return ok(batch_out(batch, job), "批次已暂停")


@router.post("/collect/batches/{batch_id}/resume")
def resume_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    with batch_guard(batch_id):
        db.rollback()
        batch = db.get(CollectBatch, batch_id, populate_existing=True)
        if batch is None:
            fail("批次不存在", status=404)
        if batch.status != "paused":
            fail("只有已暂停的批次可以继续", status=400)
        if batch.content_type == "comment":
            fail("评论采集尚未实现，历史评论批次不能继续", status=400)
        batch.status = "running"
        batch.started_at = batch.started_at or utcnow()
        job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch_id, CollectJob.channel == batch.platform).execution_options(populate_existing=True))
        if job:
            job.status = "running"
            if job.diagnostics:
                job.diagnostics = {**job.diagnostics, "stopReason": None}
        db.commit()
        data = batch_out(batch, job)
        start_batch(batch.id)
        return ok(data, "批次已继续")


@router.delete("/collect/batches/{batch_id}")
def delete_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    with batch_guard(batch_id):
        db.rollback()
        batch = db.get(CollectBatch, batch_id, populate_existing=True)
        if batch is None:
            fail("批次不存在", status=404)
        if batch.status != "failed":
            fail("只有失败的批次可以删除", status=400)
        jobs = db.scalars(select(CollectJob).where(CollectJob.batch_id == batch_id)).all()
        items = db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch_id)).all()
        for job in jobs:
            db.delete(job)
        for item in items:
            db.delete(item)
        db.delete(batch)
        db.commit()
        return ok(
            {"id": batch_id, "deletedJobs": len(jobs), "deletedReviewItems": len(items)},
            "批次已删除",
        )
