"""采集审核（api.md 第 7 节）：队列、详情、人工复筛、批量复筛、删除、AI 重跑、AI 覆盖、入库。

@doc REQ-013 R20-R25：AI 侧字段只在初筛、重跑、覆盖时改写，人工侧字段单独留痕。
@doc REQ-024 R1-R7：列表只返回待审批入库项，丢弃改为硬删除且已入库项受保护。
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.deps import require_perm
from app.core.responses import fail, ok
from app.core.screening import load_model_config, screen
from app.core.video_parse import is_video_link
from app.models.material import Material, MaterialVideo
from app.models.review import ReviewItem
from app.models.user import User

router = APIRouter(tags=["review"])

STATUS_VALUES = (
    "all",
    "ai_pass",
    "ai_fail",
    "ai_timeout",
)
HUMAN_VALUES = ("ok", "drop", "pending")
FINAL_BY_HUMAN = {"ok": "in_review", "drop": "dropped", "pending": "queued"}
COUNT_KEYS = (
    "all",
    "ai_pass",
    "ai_fail",
    "ai_timeout",
)
TAG_MAX_LEN = 32


class HumanIn(BaseModel):
    status: str
    tags: list[str] = Field(default_factory=list)
    note: str | None = None


class BatchHumanIn(BaseModel):
    ids: list[int] = Field(default_factory=list)
    status: str
    tags: list[str] = Field(default_factory=list)
    note: str | None = None


class OverrideIn(BaseModel):
    status: str
    score: float | None = None
    reason: str | None = None
    suggestedTags: list[str] = Field(default_factory=list)


class IngestIn(BaseModel):
    ids: list[int] = Field(default_factory=list)


class DeleteIn(BaseModel):
    ids: list[int] = Field(default_factory=list)


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _snap(item: ReviewItem) -> dict[str, Any]:
    return item.ai_model_snap if isinstance(item.ai_model_snap, dict) else {}


def item_out(item: ReviewItem) -> dict[str, Any]:
    snap = _snap(item)
    return {
        "id": item.id,
        "title": item.title,
        "platform": item.platform,
        "type": item.content_type,
        "author": item.author,
        "cover": item.id % 6,
        "coverUrl": item.cover_url,
        "content": item.content,
        "url": item.url,
        "stats": {
            "likes": item.stats_likes,
            "comments": item.stats_comments,
            "shares": item.stats_shares,
            "views": item.stats_views,
            "upvotes": item.stats_upvotes,
        },
        "presetId": item.preset_id,
        "batchId": item.batch_id,
        "createdAt": _iso(item.created_at),
        "publishAt": _iso(item.publish_at),
        "finalStatus": item.final_status,
        "ai": {
            "status": item.ai_status,
            "model": snap.get("model"),
            "provider": snap.get("provider"),
            "modelVersion": snap.get("model_version"),
            "promptVersion": snap.get("prompt_version"),
            "promptSnapshot": snap.get("prompt_snapshot"),
            "score": float(item.ai_score) if item.ai_score is not None else None,
            "reason": item.ai_reason,
            "suggestedTags": list(item.ai_suggested_tags or []),
            "ranAt": _iso(item.ai_run_at),
        },
        "human": {
            "status": item.human_status,
            "tags": list(item.human_tags or []),
            "note": item.human_note,
            "actorId": item.human_actor_id,
            "ranAt": _iso(item.human_run_at),
            "aiOverride": bool(item.human_ai_override),
        },
        "aiOverride": {
            "reason": item.ai_override_reason,
            "at": _iso(item.ai_override_at),
        },
    }


def _tags(values: list[str] | None) -> list[str]:
    tags: list[str] = []
    for value in values or []:
        text = str(value).strip()[:TAG_MAX_LEN]
        if text and text not in tags:
            tags.append(text)
    return tags


def _matches(item: ReviewItem, keyword: str) -> bool:
    if not keyword:
        return True
    # @doc api.md 第 7 节：关键词命中 title、author、content、ai.reason、human.note
    haystack = " ".join(
        [
            item.title or "",
            item.author or "",
            item.content or "",
            item.ai_reason or "",
            item.human_note or "",
        ]
    ).lower()
    return keyword in haystack


def _awaiting_approval(item: ReviewItem) -> bool:
    """@doc REQ-024 R1：列表只显示待审批入库项，人工已通过、已丢弃、已入库的项不显示。"""
    return item.final_status != "library" and item.human_status not in ("ok", "drop")


def _in_status(item: ReviewItem, status: str) -> bool:
    return True if status == "all" else item.ai_status == status[3:]


def _not_in_materials(stmt):
    """@doc REQ-026 R1/R2/R4：与素材库同渠道同链接的审核项不显示，去重后才进列表。"""
    duplicate = (
        select(Material.id)
        .where(Material.platform == ReviewItem.platform, Material.url == ReviewItem.url)
        .exists()
    )
    return stmt.where(~duplicate)


def _lock_items(db: Session, ids: list[int]) -> dict[int, ReviewItem]:
    items: dict[int, ReviewItem] = {}
    for item_id in sorted(set(ids)):
        item = db.scalar(
            select(ReviewItem)
            .where(ReviewItem.id == item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if item is not None:
            items[item_id] = item
    return items


def _get_item(db: Session, item_id: int, *, for_update: bool = False) -> ReviewItem:
    item = _lock_items(db, [item_id]).get(item_id) if for_update else db.get(ReviewItem, item_id)
    if item is None:
        fail("审核项不存在", status=404)
    return item


def _editable(item: ReviewItem) -> None:
    if item.final_status == "library":
        fail("该审核项已入库，不能再修改", status=400)


def _apply_human(
    item: ReviewItem, status: str, tags: list[str], note: str | None, user: User
) -> None:
    """@doc REQ-013 R21/R22：写人工侧字段并同步 final_status；覆盖 AI 结论时留痕。"""
    item.human_status = status
    item.human_tags = _tags(tags)
    item.human_note = (note or "").strip() or None
    item.human_actor_id = user.id
    item.human_run_at = utcnow()
    item.final_status = FINAL_BY_HUMAN[status]
    if status == "ok" and item.ai_status != "pass":
        item.human_ai_override = 1


def _model_distribution(rows: list[ReviewItem]) -> list[dict[str, Any]]:
    """@doc REQ-013 R20：按模型与提示词版本聚合，供前端展示模型效果。"""
    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for item in rows:
        snap = _snap(item)
        key = (
            str(snap.get("model") or "未记录"),
            str(snap.get("prompt_version") or "-"),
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
            },
        )
        group["total"] += 1
        if item.ai_status in ("pass", "fail", "timeout"):
            group[item.ai_status] += 1
        else:
            group["pending"] += 1
    for group in groups.values():
        screened = group["pass"] + group["fail"]
        group["passRate"] = round(group["pass"] / screened, 3) if screened else None
    return list(groups.values())


@router.get("/review/items")
def list_items(
    status: str = Query("all"),
    presetId: str = Query("all"),
    batchId: int | None = Query(None),
    q: str = Query(""),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.view")),
) -> dict:
    if status not in STATUS_VALUES:
        fail("状态取值不合法", status=400)
    stmt = select(ReviewItem)
    if presetId != "all":
        try:
            preset_id = int(presetId)
        except ValueError:
            fail("预设 id 不合法", status=400)
        stmt = stmt.where(ReviewItem.preset_id == preset_id)
    if batchId is not None:
        stmt = stmt.where(ReviewItem.batch_id == batchId)
    stmt = _not_in_materials(stmt)
    keyword = q.strip().lower()
    rows = [
        item
        for item in db.scalars(
            stmt.order_by(ReviewItem.created_at.desc(), ReviewItem.id.desc())
        ).all()
        if _matches(item, keyword) and _awaiting_approval(item)
    ]

    counts = {key: 0 for key in COUNT_KEYS}
    for item in rows:
        counts["all"] += 1
        if item.ai_status in ("pass", "fail", "timeout"):
            counts[f"ai_{item.ai_status}"] += 1

    filtered = [item for item in rows if _in_status(item, status)]
    start = (page - 1) * size
    return ok(
        {
            "items": [item_out(item) for item in filtered[start : start + size]],
            "total": len(filtered),
            "page": page,
            "size": size,
            "counts": counts,
            "modelDistribution": _model_distribution(rows),
        }
    )


@router.get("/review/items/{item_id}")
def get_item(
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.view")),
) -> dict:
    return ok(item_out(_get_item(db, item_id)))


@router.patch("/review/items/{item_id}/human")
def update_human(
    item_id: int,
    body: HumanIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("library.write")),
) -> dict:
    if body.status not in HUMAN_VALUES:
        fail("人工复筛状态不合法", status=400)
    item = _get_item(db, item_id, for_update=True)
    _editable(item)
    _apply_human(item, body.status, body.tags, body.note, user)
    db.commit()
    db.refresh(item)
    return ok(item_out(item), "人工复筛已保存")


@router.post("/review/items/batch-human")
def batch_human(
    body: BatchHumanIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("library.write")),
) -> dict:
    if body.status not in ("ok", "drop"):
        fail("批量复筛状态只能是 ok 或 drop", status=400)
    if not body.ids:
        fail("请选择审核项", status=400)
    locked = _lock_items(db, body.ids)
    updated = 0
    skipped: list[dict[str, Any]] = []
    for item_id in dict.fromkeys(body.ids):
        item = locked.get(item_id)
        if item is None:
            skipped.append({"id": item_id, "reason": "审核项不存在"})
            continue
        if item.final_status == "library":
            skipped.append({"id": item_id, "reason": "已入库，不能再修改"})
            continue
        _apply_human(item, body.status, body.tags, body.note, user)
        updated += 1
    db.commit()
    return ok({"updated": updated, "skipped": skipped}, f"已更新 {updated} 条")


@router.post("/review/items/{item_id}/ai-rerun")
def rerun_ai(
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.write")),
) -> dict:
    """@doc REQ-013 R19/R23：用当前唯一启用模型重算并覆盖快照；模型不可用时标 timeout。"""
    item = _get_item(db, item_id, for_update=True)
    _editable(item)
    cfg, cfg_error = load_model_config(db)
    if cfg is None:
        item.ai_status = "timeout"
        item.ai_reason = cfg_error
        item.ai_run_at = utcnow()
        db.commit()
        db.refresh(item)
        return ok(item_out(item), cfg_error)
    result = screen(cfg, item.title, item.author or "", item.content or "")
    item.ai_status = result.status
    item.ai_score = result.score
    item.ai_reason = result.reason
    item.ai_suggested_tags = result.tags
    item.ai_model_id = cfg["id"]
    item.ai_model_snap = result.snap
    item.ai_run_at = utcnow()
    db.commit()
    db.refresh(item)
    return ok(item_out(item), "AI 初筛已重跑")


@router.post("/review/items/{item_id}/ai-override")
def override_ai(
    item_id: int,
    body: OverrideIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.write")),
) -> dict:
    """@doc REQ-013 R24：人工覆盖 AI 结论，模型快照保留，覆盖原因与时间单独留痕。"""
    if body.status not in ("pass", "fail"):
        fail("AI 结论只能覆盖为 pass 或 fail", status=400)
    item = _get_item(db, item_id, for_update=True)
    _editable(item)
    reason = (body.reason or "").strip() or f"人工覆盖为 {body.status}"
    item.ai_status = body.status
    item.ai_score = None if body.score is None else round(min(max(float(body.score), 0.0), 1.0), 3)
    item.ai_reason = reason[:500]
    item.ai_suggested_tags = _tags(body.suggestedTags)
    item.human_ai_override = 1
    item.ai_override_reason = reason[:500]
    item.ai_override_at = utcnow()
    db.commit()
    db.refresh(item)
    return ok(item_out(item), "AI 结论已覆盖")


@router.post("/review/items/ingest")
def ingest(
    body: IngestIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("library.write")),
) -> dict:
    """@doc REQ-023 R1-R5：人工审核可直接入库；确认入库即把人审记为通过并写审核人与时间。"""
    if not body.ids:
        fail("请选择要入库的审核项", status=400)
    locked = _lock_items(db, body.ids)
    items: list[ReviewItem] = []
    rejected: list[dict[str, Any]] = []
    for item_id in dict.fromkeys(body.ids):
        item = locked.get(item_id)
        if item is None:
            rejected.append({"id": item_id, "reason": "审核项不存在"})
        else:
            items.append(item)
    if rejected:
        fail(
            "存在不能入库的审核项：" + "；".join(f"{r['id']} {r['reason']}" for r in rejected),
            status=400,
            data=rejected,
        )

    ingested = 0
    skipped: list[dict[str, Any]] = []
    for item in items:
        if item.final_status == "library" or db.scalar(
            select(Material.id).where(Material.review_item_id == item.id)
        ):
            skipped.append({"id": item.id, "reason": "已入库"})
            continue
        snap = _snap(item)
        tags = _tags(item.human_tags) or _tags(item.ai_suggested_tags) or ["未分类"]
        db.add(
            Material(
                platform=item.platform,
                content_type=item.content_type,
                cover=item.id % 6,
                title=item.title,
                author=item.author or "未标注作者",
                tags=tags,
                content=item.content or "（暂无正文摘录）",
                url=item.url,
                note=item.human_note or "（暂无备注）",
                batch=str(item.batch_id),
                stats_likes=item.stats_likes,
                stats_comments=item.stats_comments,
                stats_shares=item.stats_shares,
                collected_at=item.created_at,
                starred=False,
                review_item_id=item.id,
                source_batch_id=item.batch_id,
                source_preset_id=item.preset_id,
                ai_model_id=item.ai_model_id,
                ai_model=str(snap.get("model") or "") or None,
                ai_score=item.ai_score,
                cover_url=item.cover_url,
                ingest_actor_id=user.id,
                ingest_at=utcnow(),
                # @doc BUG-012：B 站、抖音视频页入库即记为视频，直链过期且带签名，不保存
                video=MaterialVideo(video_url=None) if is_video_link(item.platform, item.url) else None,
            )
        )
        _apply_human(item, "ok", list(item.human_tags or []), item.human_note, user)
        item.final_status = "library"
        ingested += 1
    db.commit()
    return ok({"ingested": ingested, "skipped": skipped}, f"已入库 {ingested} 条")


@router.post("/review/items/delete")
def delete_items(
    body: DeleteIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.write")),
) -> dict:
    """@doc REQ-024 R3-R7：硬删除审核项，不可恢复；已入库与不存在的项跳过并写原因。"""
    ids = list(dict.fromkeys(body.ids))
    if not ids:
        fail("请选择要删除的审核项", status=400)
    locked = _lock_items(db, ids)
    deleted = 0
    skipped: list[dict[str, Any]] = []
    for item_id in ids:
        item = locked.get(item_id)
        if item is None:
            skipped.append({"id": item_id, "reason": "审核项不存在"})
            continue
        if item.final_status == "library" or db.scalar(
            select(Material.id).where(Material.review_item_id == item.id)
        ):
            skipped.append({"id": item_id, "reason": "已入库，不能删除"})
            continue
        db.delete(item)
        deleted += 1
    db.commit()
    return ok({"deleted": deleted, "skipped": skipped}, f"已删除 {deleted} 条")
