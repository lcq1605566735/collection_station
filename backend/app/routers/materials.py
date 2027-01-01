"""素材库（api.md 第 5 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。"""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core import video_clips
from app.core.breakdown import generate, run_task, save_template, start_task, task_stage
from app.core.db import get_db, utcnow
from app.core.deps import require_perm
from app.core.responses import fail, ok, page
from app.core.viral import ViralImport, import_note, video_fields
from app.models.material import Material, MaterialBreakdown, MaterialBreakdownTask, MaterialComment, MaterialMedia, MaterialTemplate
from app.models.platform import Platform
from app.models.user import User

router = APIRouter(tags=["materials"])

TYPE_VALUES = ("article", "comment")
SORT_VALUES = ("new", "hot", "old", "title")
SORT_ORDERS = {
    "new": (Material.collected_at.desc(), Material.id.desc()),
    "hot": (Material.stats_likes.desc(), Material.id.desc()),
    "old": (Material.collected_at.asc(), Material.id.asc()),
    "title": (Material.title.asc(), Material.id.asc()),
}
# @doc api.md 第 5 节：原型网格标注每页 9 条
DEFAULT_SIZE = 9


class MaterialCreate(BaseModel):
    platform: str
    type: str
    title: str
    author: str | None = None
    content: str | None = None
    url: str | None = None
    note: str | None = None
    tags: list[str] = Field(default_factory=list)
    batch: str | None = None


class StarUpdate(BaseModel):
    starred: bool | None = None


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _timing_out(material: Material) -> dict:
    task = material.task
    if task and task.status == 'running':
        start, end = task.created_at, None
    elif material.breakdown and material.breakdown.timing:
        timing = material.breakdown.timing
        start, end = timing.started_at, timing.completed_at
    else:
        return {}
    seconds = max(0, int(((end or utcnow()) - start).total_seconds()))
    return {'timing': {'startedAt': _iso(start), 'completedAt': _iso(end), 'elapsedSeconds': seconds}}


def _task_out(material: Material) -> dict | None:
    task = material.task
    if not task:
        return None
    out = {"status": task.status, "error": task.error}
    # @doc REQ-037 R8：阶段进度只在进程内维护，没有阶段时不返回该字段
    stage = task_stage(material.id)
    if stage:
        out["stage"] = stage
    return out


def _material_out(material: Material) -> dict:
    return {
        "id": material.id,
        "platform": material.platform,
        "type": material.content_type,
        "cover": material.cover,
        "coverUrl": material.cover_url,
        "images": [image["url"] for image in material.media.images] if material.media else [],
        "viral": bool(material.media and material.media.viral_note_id),
        **video_fields(material),
        **({"decomposed": True} if material.breakdown else {}),
        **_timing_out(material),
        **({"aiSummary": material.summary.text} if material.summary else {}),
        **({"task": _task_out(material)} if material.task else {}),
        "title": material.title,
        "author": material.author,
        "tags": list(material.tags or []),
        "content": material.content,
        "url": material.media.source_url if material.media else material.url,
        "note": material.note,
        "batch": material.batch,
        "stats": {
            "likes": material.stats_likes,
            "comments": material.stats_comments,
            "shares": material.stats_shares,
            "collects": material.media.collects if material.media else 0,
        },
        "collectedAt": _iso(material.collected_at),
        "starred": material.starred,
        # @doc REQ-013 R25：审核入库的来源留痕，手动新增的素材这些字段为空
        "source": {
            "reviewItemId": material.review_item_id,
            "batchId": material.source_batch_id,
            "presetId": material.source_preset_id,
            "aiModel": material.ai_model,
            "aiScore": float(material.ai_score) if material.ai_score is not None else None,
            "ingestedAt": _iso(material.ingest_at),
        },
    }


def _matches(material: Material, keyword: str, tag: str) -> bool:
    tags = list(material.tags or [])
    if tag != "all" and tag not in tags:
        return False
    if not keyword:
        return True
    # @doc api.md 第 5 节：关键词命中 title、author、content、note、tags；
    # tags 为 JSON 列（默认 ensure_ascii 序列化），SQL 侧无法可靠匹配中文，统一在应用层比对
    haystack = " ".join(
        [material.title or "", material.author or "", material.content or "", material.note or "", " ".join(tags)]
    ).lower()
    return keyword in haystack


def _get_material(db: Session, material_id: int) -> Material:
    material = db.get(Material, material_id)
    if material is None:
        fail("素材不存在", status=404)
    return material


@router.post("/viral/import")
def import_viral(payload: ViralImport, db: Session = Depends(get_db),
                 _: User = Depends(require_perm("library.write"))) -> dict:
    return ok(_material_out(import_note(db, payload.url)))


@router.get("/materials")
def list_materials(
    q: str = "",
    platform: str = "all",
    type: str = "all",
    tag: str = "all",
    batch: str = "all",
    sort: str = "new",
    viral: bool = False,
    decomposition: Literal["pending", "running", "done", "all"] = "all",
    page_no: int = Query(1, ge=1, alias="page"),
    size: int = Query(DEFAULT_SIZE, ge=1),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.view")),
) -> dict:
    if type != "all" and type not in TYPE_VALUES:
        fail("类型取值不合法", status=400)
    if sort not in SORT_VALUES:
        fail("排序取值不合法", status=400)

    stmt = select(Material).options(
        joinedload(Material.media), joinedload(Material.video),
        joinedload(Material.breakdown).load_only(MaterialBreakdown.material_id).joinedload(MaterialBreakdown.timing),
        joinedload(Material.summary), joinedload(Material.task),
    )
    if decomposition == "pending":
        stmt = stmt.where(~Material.breakdown.has(), ~Material.task.has())
    elif decomposition == "running":
        stmt = stmt.where(Material.task.has(MaterialBreakdownTask.status == 'running'))
    elif decomposition == "done":
        stmt = stmt.where(Material.breakdown.has(), ~Material.task.has(MaterialBreakdownTask.status == 'running'))
    if viral:
        stmt = stmt.where(Material.media.has(MaterialMedia.viral_note_id.is_not(None)))
    if platform != "all":
        stmt = stmt.where(Material.platform == platform)
    if type != "all":
        stmt = stmt.where(Material.content_type == type)
    if batch != "all":
        stmt = stmt.where(Material.batch == batch)
    keyword = q.strip().lower()
    rows = [
        material
        for material in db.scalars(stmt.order_by(*SORT_ORDERS[sort])).all()
        if _matches(material, keyword, tag)
    ]
    start = (page_no - 1) * size
    items = [_material_out(material) for material in rows[start : start + size]]
    return page(items, len(rows), page=page_no, size=size)


@router.get("/materials/{material_id}")
def get_material(
    material_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.view")),
) -> dict:
    return ok(_material_out(_get_material(db, material_id)))


class BreakdownRequest(BaseModel):
    duration: float | None = Field(None, gt=0, le=86400, allow_inf_nan=False)
    evidence: str | None = Field(None, max_length=20000)
    upgrade: bool = False


class TemplateAction(BaseModel):
    action: Literal["enable", "disable", "use"]


def _breakdown_out(material: Material) -> dict:
    result = material.breakdown
    return {
        "fields": result.fields if result else None, "clips": result.clips if result else None,
        "tplId": material.template.id if material.template else None,
        "aiSummary": material.summary.text if material.summary else None,
        "task": _task_out(material),
        **_timing_out(material),
    }


def _template_out(template: MaterialTemplate) -> dict:
    return {
        "id": template.id, "materialId": template.material_id, "name": template.name,
        "formula": template.formula, "tags": template.tags, "status": template.status, "uses": template.uses,
    }


@router.get("/breakdown/pending-count")
def pending_count(db: Session = Depends(get_db), _: User = Depends(require_perm("library.view"))) -> dict:
    count = db.scalar(select(func.count()).select_from(Material).where(
        Material.media.has(MaterialMedia.viral_note_id.is_not(None)), ~Material.breakdown.has(), ~Material.task.has(),
    ))
    return ok({"count": count})


@router.get("/materials/{material_id}/breakdown")
def get_breakdown(material_id: int, db: Session = Depends(get_db),
                  _: User = Depends(require_perm("library.view"))) -> dict:
    return ok(_breakdown_out(_get_material(db, material_id)))


@router.post("/materials/{material_id}/breakdown")
def create_breakdown(material_id: int, body: BreakdownRequest, background: BackgroundTasks,
                     db: Session = Depends(get_db), _: User = Depends(require_perm("library.write"))) -> dict:
    material = _get_material(db, material_id)
    if start_task(db, material, body.duration, body.evidence, body.upgrade):
        db.refresh(material, ["task"])
        background.add_task(run_task, material_id, body.duration, body.evidence, body.upgrade)
    return ok(_breakdown_out(material))


@router.delete("/materials/{material_id}/breakdown")
def delete_breakdown(material_id: int, db: Session = Depends(get_db),
                     _: User = Depends(require_perm("library.write"))) -> dict:
    # @doc REQ-038 R3：只删拆解结果、用时与失败任务记录，素材、模板、总结与视频记录保留
    _get_material(db, material_id)
    task = db.get(MaterialBreakdownTask, material_id, with_for_update=True)
    if task and task.status == "running":
        fail("正在拆解中，请等待完成后再删除", status=409)
    result = db.get(MaterialBreakdown, material_id, with_for_update=True)
    if not result:
        fail("拆解结果不存在", status=404)
    # @doc REQ-039 R7：片段目录随拆解结果一起删除
    files = result.clips.get("files") if isinstance(result.clips, dict) else None
    db.delete(result)
    if task:
        db.delete(task)
    db.commit()
    video_clips.remove_files(files)
    return ok(None)


@router.get("/materials/{material_id}/breakdown/clips/{key}")
def breakdown_clip(material_id: int, key: str, db: Session = Depends(get_db),
                   _: User = Depends(require_perm("library.view"))) -> FileResponse:
    # @doc REQ-039 R4：只按拆解结果登记的相对路径取片段文件
    result = db.get(MaterialBreakdown, material_id)
    files = result.clips.get("files") if result and isinstance(result.clips, dict) else None
    path = video_clips.resolve(files.get(key)) if isinstance(files, dict) else None
    if not path:
        fail("片段文件不存在，请重新拆解", status=404)
    return FileResponse(path, media_type="video/mp4", filename=path.name)


@router.post("/materials/{material_id}/summary")
def create_summary(material_id: int, db: Session = Depends(get_db),
                   _: User = Depends(require_perm("library.write"))) -> dict:
    result = generate(db, _get_material(db, material_id), summary=True)
    return ok({"aiSummary": result.text})


@router.post("/materials/{material_id}/template")
def create_template(material_id: int, db: Session = Depends(get_db),
                    _: User = Depends(require_perm("library.write"))) -> dict:
    return ok(_template_out(save_template(db, _get_material(db, material_id))))


@router.get("/templates")
def list_templates(db: Session = Depends(get_db), _: User = Depends(require_perm("library.view"))) -> dict:
    rows = db.scalars(select(MaterialTemplate).order_by(MaterialTemplate.id.desc()))
    return ok([_template_out(row) for row in rows])


@router.patch("/templates/{template_id}")
def update_template(template_id: int, body: TemplateAction, db: Session = Depends(get_db),
                    _: User = Depends(require_perm("library.write"))) -> dict:
    template = db.get(MaterialTemplate, template_id, with_for_update=True)
    if not template:
        fail("模板不存在", status=404)
    if body.action == "use":
        if template.status != "enabled":
            fail("请先启用模板", status=400)
        template.uses += 1
    else:
        template.status = "enabled" if body.action == "enable" else "disabled"
    db.commit()
    return ok(_template_out(template))


@router.delete("/templates/{template_id}")
def delete_template(template_id: int, db: Session = Depends(get_db),
                    _: User = Depends(require_perm("library.write"))) -> dict:
    template = db.get(MaterialTemplate, template_id, with_for_update=True)
    if not template:
        fail("模板不存在", status=404)
    db.delete(template)
    db.commit()
    return ok(None)


@router.get("/materials/{material_id}/comments")
def list_material_comments(
    material_id: int,
    parent_id: int | None = Query(None, alias="parentId", ge=1),
    page_no: int = Query(1, alias="page", ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.view")),
) -> dict:
    _get_material(db, material_id)
    c = MaterialComment
    scope = c.material_id == material_id
    if parent_id is not None and db.scalar(select(c.id).where(scope, c.id == parent_id)) is None:
        fail("评论不存在", status=404)
    level = c.parent_id == parent_id
    count = select(func.count()).select_from(c).where(scope)
    rows = db.scalars(select(c).where(scope, level).order_by(c.id)
                      .offset((page_no - 1) * size).limit(size)).all()
    replies = dict(db.execute(
        select(c.parent_id, func.count()).where(scope, c.parent_id.in_([r.id for r in rows]))
        .group_by(c.parent_id)
    ).all()) if rows else {}
    items = [{
        "id": r.id, "parentId": r.parent_id, "author": r.author, "content": r.content,
        "likes": r.likes, "publishedAt": _iso(r.published_at), "replyCount": replies.get(r.id, 0),
    } for r in rows]
    result = page(items, db.scalar(count.where(level)), page_no, size)
    result["data"]["collectedTotal"] = db.scalar(count)
    return result


@router.post("/materials")
def create_material(
    body: MaterialCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.write")),
) -> dict:
    title = body.title.strip()
    if not title:
        fail("标题不能为空", status=400)
    if body.type not in TYPE_VALUES:
        fail("类型取值不合法", status=400)
    if db.get(Platform, body.platform) is None:
        fail("渠道不存在", status=400)
    tags = [tag.strip() for tag in body.tags if tag.strip()]
    # @doc api.md 第 5 节：只保证 stats 初始为 0、starred 为 false；
    # 空字段沿用原型 save-material 的回落文案，封面不随机
    material = Material(
        platform=body.platform,
        content_type=body.type,
        cover=0,
        title=title,
        author=(body.author or "").strip() or "未标注作者",
        tags=tags or ["未分类"],
        content=(body.content or "").strip() or "（暂无正文摘录）",
        url=(body.url or "").strip() or "https://example.com/item",
        note=(body.note or "").strip() or "（暂无备注）",
        batch=(body.batch or "").strip() or None,
        collected_at=utcnow(),
        starred=False,
    )
    db.add(material)
    db.commit()
    db.refresh(material)
    return ok(_material_out(material))


@router.patch("/materials/{material_id}/star")
def update_star(
    material_id: int,
    body: StarUpdate | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.view")),
) -> dict:
    material = _get_material(db, material_id)
    # @doc api.md 第 5 节：入参 starred 缺省时按原型的点击即翻转处理
    material.starred = (not material.starred) if body is None or body.starred is None else body.starred
    db.commit()
    db.refresh(material)
    return ok(_material_out(material))
