"""条件预设（api.md 第 4 节）：列表、新建、修改、删除、执行预设。

@doc REQ-013 R2-R6：预设执行按渠道逐个建批次并立即在后台线程真实采集。
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import search_catalog
from app.core.db import get_db
from app.core.deps import require_perm
from app.core.match_rules import RULES_KEY, normalize_rules
from app.core.responses import fail, ok
from app.core.worker import start_batch
from app.models.batch import CollectBatch
from app.models.platform import Platform
from app.models.preset import CollectPreset
from app.models.tool import Tool
from app.models.user import User
from app.routers.collect import batch_out, default_conds, launch_batch

router = APIRouter(tags=["presets"])

SCOPES = ("article",)
DEFAULT_ICON = "filter"
DEFAULT_COLOR = "#3b82f6"
NAME_MAX_LEN = 64
DEFAULT_LIMIT = 20
MAX_LIMIT = 200
# @doc api.md 第 4 节：filter 的 8 个键，入参用扁平字段传
FILTER_KEYS = ("keyword", "publish", "likes", "views", "upvotes", "zone", "notes", "limit")
INT_KEYS = ("likes", "views", "upvotes")


class PresetIn(BaseModel):
    name: str | None = None
    desc: str | None = None
    scope: str = "article"
    channels: list[str] = Field(default_factory=list)
    icon: str | None = None
    color: str | None = None
    keyword: str | None = None
    publish: str | None = None
    likes: int | None = None
    views: int | None = None
    upvotes: int | None = None
    zone: str | None = None
    notes: str | None = None
    limit: int | None = None
    rules: Any = None


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def preset_out(preset: CollectPreset) -> dict[str, Any]:
    return {
        "id": preset.id,
        "name": preset.name,
        "icon": preset.icon,
        "color": preset.color,
        "scope": preset.scope,
        "channels": list(preset.channels or []),
        "desc": preset.description,
        "filter": dict(preset.filters or {}),
        "author": preset.author,
        "createdAt": _iso(preset.created_at),
        "runs": preset.runs,
    }


def _limit_out(value: int | None) -> int:
    """@doc REQ-025 R1/R4：每次采集条数只接受 1–200 的整数。"""
    if value is None or value < 1 or value > MAX_LIMIT:
        fail("每次采集条数必须为 1–200 的整数", status=400)
    return int(value)


def _stored_limit(value: Any) -> int:
    """@doc REQ-025 R5：已存条数不可用时回落缺省。"""
    return value if isinstance(value, int) and 1 <= value <= MAX_LIMIT else DEFAULT_LIMIT


def _filter_out(body: PresetIn, keys: set[str]) -> dict[str, Any]:
    """@doc REQ-013 R3/R4：只取本次传入的 filter 键，整体替换。"""
    result: dict[str, Any] = {}
    for key in keys:
        value = getattr(body, key)
        if key == "limit":
            result[key] = _limit_out(value)
        elif key in INT_KEYS:
            if value is None or value < 0:
                fail(f"{key} 必须为非负整数", status=400)
            result[key] = int(value)
        else:
            text = (value or "").strip()
            if text:
                result[key] = text
    return result


def _rules_out(value: Any) -> list[dict[str, Any]]:
    """@doc REQ-032 R6：匹配规则入参校验，非法 400；空规则不落库。"""
    try:
        return normalize_rules(value)
    except ValueError as exc:
        fail(str(exc), status=400)


def _create_filters(body: PresetIn) -> dict[str, Any]:
    """@doc REQ-025 R4：新建预设必须带每次采集条数，未传落缺省。"""
    keys = {key for key in FILTER_KEYS if key in body.model_fields_set and key != "limit"}
    filters = _filter_out(body, keys)
    filters["limit"] = DEFAULT_LIMIT if body.limit is None else _limit_out(body.limit)
    if "rules" in body.model_fields_set:
        rules = _rules_out(body.rules)
        if rules:
            filters[RULES_KEY] = rules
    return filters


def _check_channels(db: Session, channels: list[str]) -> list[str]:
    if not channels:
        fail("至少选择一个渠道", status=400)
    result: list[str] = []
    for channel in channels:
        if db.get(Platform, channel) is None:
            fail(f"渠道不存在：{channel}", status=400)
        if channel not in result:
            result.append(channel)
    return result


def _get_preset(db: Session, preset_id: int) -> CollectPreset:
    preset = db.get(CollectPreset, preset_id)
    if preset is None:
        fail("预设不存在", status=404)
    return preset


def _pick_tool(db: Session, channel: str, scope: str) -> Tool | None:
    """@doc REQ-013 R6：取绑定该渠道、已启用、已配采集内容类型的工具，优先与预设 scope 一致。"""
    tools = db.scalars(
        select(Tool)
        .where(
            Tool.platform == channel,
            Tool.enabled.is_(True),
            Tool.kind == 'api',
            Tool.content_type.is_not(None),
        )
        .order_by(Tool.id)
    ).all()
    for tool in tools:
        if tool.content_type == scope:
            return tool
    return None


@router.get("/presets")
def list_presets(
    limit: int | None = Query(None, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.view")),
) -> dict:
    stmt = select(CollectPreset).order_by(CollectPreset.created_at.desc(), CollectPreset.id.desc())
    if limit is not None:
        stmt = stmt.limit(limit)
    return ok({"items": [preset_out(preset) for preset in db.scalars(stmt).all()]})


@router.post("/presets")
def create_preset(
    body: PresetIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("collect.run")),
) -> dict:
    name = (body.name or "").strip()
    if not name:
        fail("预设名称不能为空", status=400)
    if len(name) > NAME_MAX_LEN:
        fail(f"预设名称不能超过 {NAME_MAX_LEN} 字", status=400)
    if body.scope not in SCOPES:
        fail("当前仅支持 article 预设，评论采集尚未实现", status=400)
    preset = CollectPreset(
        name=name,
        icon=(body.icon or "").strip() or DEFAULT_ICON,
        color=(body.color or "").strip() or DEFAULT_COLOR,
        scope=body.scope,
        channels=_check_channels(db, body.channels),
        description=(body.desc or "").strip() or None,
        filters=_create_filters(body),
        author=user.name,
        runs=0,
        created_by=user.id,
    )
    db.add(preset)
    db.commit()
    db.refresh(preset)
    return ok(preset_out(preset), "预设已创建")


@router.put("/presets/{preset_id}")
def update_preset(
    preset_id: int,
    body: PresetIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    """@doc REQ-013 R4：传入字段覆盖，未传字段保留；filter 只要有传入就整体替换。"""
    preset = _get_preset(db, preset_id)
    given = body.model_fields_set
    if "name" in given:
        name = (body.name or "").strip()
        if not name:
            fail("预设名称不能为空", status=400)
        if len(name) > NAME_MAX_LEN:
            fail(f"预设名称不能超过 {NAME_MAX_LEN} 字", status=400)
        preset.name = name
    if "scope" in given:
        if body.scope not in SCOPES:
            fail("当前仅支持 article 预设，评论采集尚未实现", status=400)
        preset.scope = body.scope
    if "channels" in given:
        preset.channels = _check_channels(db, body.channels)
    if "desc" in given:
        preset.description = (body.desc or "").strip() or None
    if "icon" in given:
        preset.icon = (body.icon or "").strip() or DEFAULT_ICON
    if "color" in given:
        preset.color = (body.color or "").strip() or DEFAULT_COLOR
    filter_keys = {key for key in FILTER_KEYS if key in given}
    if filter_keys:
        filters = _filter_out(body, filter_keys)
        if "limit" not in filter_keys:
            filters["limit"] = _stored_limit((preset.filters or {}).get("limit"))
        # @doc REQ-032 R5：规则显式传入则整体替换，未传保留已存规则
        stored_rules = (preset.filters or {}).get(RULES_KEY)
        if "rules" in given:
            rules = _rules_out(body.rules)
            if rules:
                filters[RULES_KEY] = rules
        elif isinstance(stored_rules, list) and stored_rules:
            filters[RULES_KEY] = stored_rules
        preset.filters = filters
    elif "rules" in given:
        filters = dict(preset.filters or {})
        rules = _rules_out(body.rules)
        if rules:
            filters[RULES_KEY] = rules
        else:
            filters.pop(RULES_KEY, None)
        preset.filters = filters
    db.commit()
    db.refresh(preset)
    return ok(preset_out(preset), "预设已保存")


@router.delete("/presets/{preset_id}")
def delete_preset(
    preset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    """@doc REQ-013 R5：批次与审核项保留，只把批次的 preset_id 置空。"""
    preset = _get_preset(db, preset_id)
    for batch in db.scalars(
        select(CollectBatch).where(CollectBatch.preset_id == preset.id)
    ).all():
        batch.preset_id = None
    db.delete(preset)
    db.commit()
    return ok({"id": preset_id, "deleted": True}, "预设已删除")


@router.post("/presets/{preset_id}/run")
def run_preset(
    preset_id: int,
    limit: int | None = Query(None, ge=1, le=MAX_LIMIT),
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("collect.run")),
) -> dict:
    """@doc REQ-013 R6：按渠道逐个建批次并立即启动；起不来的渠道写明原因。@doc REQ-025 R5/R6：未传 limit 时取预设条数，条数不写入批次 filters。"""
    preset = _get_preset(db, preset_id)
    if preset.scope not in SCOPES:
        fail("评论采集尚未实现，历史评论预设不能执行", status=400)
    filters = dict(preset.filters or {})
    keyword = str(filters.get("keyword") or "").strip()
    if not keyword:
        fail("预设没有配置关键词，无法执行", status=400)
    stored = filters.pop("limit", None)
    run_limit = limit if limit is not None else _stored_limit(stored)
    # @doc REQ-032 R5：规则随查询条件落批次 conds，不写入批次 filters 列
    rules = filters.pop(RULES_KEY, None)

    batches: list[CollectBatch] = []
    skipped: list[dict[str, Any]] = []
    for channel in preset.channels or []:
        if channel not in search_catalog.CHANNELS:
            skipped.append({"channel": channel, "reason": "该渠道没有关键词列表查询接口"})
            continue
        tool = _pick_tool(db, channel, preset.scope)
        if tool is None:
            skipped.append({"channel": channel, "reason": "该渠道没有启用且已配置采集内容类型的工具"})
            continue
        try:
            base = default_conds(channel, keyword)
            if rules:
                base[RULES_KEY] = rules
            conds = search_catalog.validate_conds(channel, base)
        except ValueError as exc:
            skipped.append({"channel": channel, "reason": str(exc)})
            continue
        record = db.get(Platform, channel)
        name = f"{preset.name} · {record.name if record else channel}"
        batches.append(
            launch_batch(db, user, channel, tool, conds, run_limit, name, preset.id, filters)
        )

    if batches:
        preset.runs = (preset.runs or 0) + 1
        db.commit()
        for batch in batches:
            db.refresh(batch)
            start_batch(batch.id)
    else:
        db.rollback()
    return ok(
        {"batches": [batch_out(batch) for batch in batches], "skipped": skipped},
        f"已启动 {len(batches)} 个批次" if batches else "没有可启动的渠道",
    )
