"""采集工具（api.md 第 8 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import search_catalog
from app.core.call_log import KEEP as LOG_KEEP
from app.core.config import settings
from app.core.db import get_db, utcnow
from app.core.deps import require_perm
from app.core.responses import fail, ok
from app.core import xhs_custom
from app.core.tikhub import probe_search
from app.models.platform import Platform
from app.models.tool import Tool
from app.models.tool_call_log import ToolCallLog
from app.models.user import User

router = APIRouter(tags=["tools"])

# 原型新增工具的 config 默认值，保证出参 config 五个字段齐全
CONFIG_DEFAULTS: dict = {
    "baseUrl": "https://",
    "key": "—",
    "limit": 60,
    "concurrency": 2,
    "proxy": False,
}


class ToolConfigIn(BaseModel):
    baseUrl: str | None = None
    key: str | None = None
    limit: int | None = None
    concurrency: int | None = None
    proxy: bool | None = None


class ToolCreate(BaseModel):
    name: str
    vendor: str | None = None
    kind: str = "api"
    platform: str | None = None
    contentType: str | None = None
    note: str | None = None
    config: ToolConfigIn | None = None


class ToolUpdate(BaseModel):
    platform: str | None = None
    contentType: str | None = None
    config: ToolConfigIn | None = None


class ToolEnabledIn(BaseModel):
    enabled: bool


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _tool_out(tool: Tool) -> dict:
    return {
        "id": tool.id,
        "name": tool.name,
        "vendor": tool.vendor,
        "kind": tool.kind,
        "platform": tool.platform,
        "contentType": tool.content_type,
        "status": tool.status,
        "success": tool.success,
        "calls": tool.calls,
        "lastRun": _iso(tool.last_run),
        "enabled": tool.enabled,
        "note": tool.note,
        # @doc REQ-035：自定义工具只回显网关地址，凭据取环境变量、不入库
        "config": ({"baseUrl": (tool.config or {}).get("baseUrl") or ""}
                   if tool.kind == "xhs_custom" else dict(tool.config or {})),
    }


def _get_tool(db: Session, tool_id: int) -> Tool:
    tool = db.get(Tool, tool_id)
    if tool is None:
        fail("工具不存在", status=404)
    return tool


def _validate_binding(db: Session, platform: str | None, content_type: str | None) -> None:
    """@doc REQ-008 R1/R3：只接关键词列表查询接口，内容类型取自渠道字典 kinds。"""
    if platform not in search_catalog.CHANNELS:
        fail("该渠道没有关键词列表查询接口，不能绑定工具", status=400)
    record = db.get(Platform, platform)
    if record is None:
        fail("渠道不存在", status=404)
    if content_type == "comment":
        fail("评论采集尚未实现，不能绑定或执行评论工具", status=400)
    allowed = {
        option["value"]
        for option in search_catalog.content_type_options(list(record.kinds or []))
    }
    if content_type not in allowed:
        fail("采集内容类型不在该渠道的可采范围内", status=400)


@router.get("/tools")
def list_tools(
    kind: str | None = None,
    platform: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    stmt = select(Tool).order_by(Tool.id)
    if kind:
        stmt = stmt.where(Tool.kind == kind)
    if platform:
        stmt = stmt.where(Tool.platform == platform)
    return ok([_tool_out(tool) for tool in db.scalars(stmt).all()])


@router.get("/tools/logs")
def list_tool_logs(
    limit: int = Query(100, ge=1, le=500),
    failed: bool = Query(False),
    source: str | None = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    """@doc REQ-036 R8：工具接口调用日志，最新在前；只读，不提供清空。"""
    stmt = select(ToolCallLog)
    if failed:
        stmt = stmt.where(ToolCallLog.ok.is_(False))
    if source:
        stmt = stmt.where(ToolCallLog.source == source)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(ToolCallLog.id.desc()).limit(limit)).all()
    return ok(
        {
            "items": [
                {
                    "id": row.id,
                    "createdAt": _iso(row.created_at),
                    "source": row.source,
                    "action": row.action,
                    "target": row.target,
                    "request": row.request,
                    "ok": row.ok,
                    "httpStatus": row.http_status,
                    "upstreamCode": row.upstream_code,
                    "message": row.message,
                    "upstreamError": row.upstream_error,
                    "durationMs": row.duration_ms,
                }
                for row in rows
            ],
            "total": total,
            "kept": LOG_KEEP,
        }
    )


@router.post("/tools")
def create_tool(
    body: ToolCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    name = body.name.strip()
    if not name:
        fail("工具名称不能为空", status=400)
    if body.kind != "api":
        fail("工具管理只接关键词列表查询接口，工具类型固定为 api", status=400)
    _validate_binding(db, body.platform, body.contentType)
    config = dict(CONFIG_DEFAULTS)
    if body.config is not None:
        config.update(
            {key: value for key, value in body.config.model_dump().items() if value is not None}
        )
    config["endpoints"] = {"search": search_catalog.CHANNELS[body.platform]["endpoint"]}
    tool = Tool(
        name=name,
        vendor=body.vendor or "自建",
        kind="api",
        platform=body.platform,
        content_type=body.contentType,
        status="ok",
        success=0,
        calls="0",
        enabled=True,
        note=body.note,
        config=config,
    )
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return ok(_tool_out(tool))


@router.patch("/tools/{tool_id}")
def update_tool(
    tool_id: int,
    body: ToolUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    tool = _get_tool(db, tool_id)
    if tool.kind == "xhs_custom":
        if body.platform not in (None, 'xhs') or body.contentType not in (None, 'article'):
            fail('自定义工具仅支持小红书笔记', status=400)
        config = dict(tool.config or {})
        if body.config is not None and body.config.baseUrl is not None:
            config["baseUrl"] = body.config.baseUrl.strip()
        tool.config = config
        db.commit()
        db.refresh(tool)
        return ok(_tool_out(tool))
    if body.platform is not None or body.contentType is not None:
        platform = body.platform if body.platform is not None else tool.platform
        content_type = body.contentType if body.contentType is not None else tool.content_type
        _validate_binding(db, platform, content_type)
        if platform != tool.platform:
            # @doc REQ-008 R2：接口地址随渠道目录改写，旧的详情、评论端点不再适用
            config = dict(tool.config or {})
            config["endpoints"] = {"search": search_catalog.CHANNELS[platform]["endpoint"]}
            config.pop("searchParams", None)
            tool.config = config
        tool.platform = platform
        tool.content_type = content_type
    if body.config is not None:
        config = dict(tool.config or {})
        config.update(
            {key: value for key, value in body.config.model_dump().items() if value is not None}
        )
        tool.config = config
    db.commit()
    db.refresh(tool)
    return ok(_tool_out(tool))


@router.patch("/tools/{tool_id}/enabled")
def set_tool_enabled(
    tool_id: int,
    body: ToolEnabledIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    tool = _get_tool(db, tool_id)
    if body.enabled:
        _validate_binding(db, tool.platform, tool.content_type)
    tool.enabled = body.enabled
    db.commit()
    db.refresh(tool)
    return ok(_tool_out(tool))


@router.post("/tools/{tool_id}/test")
def test_tool(
    tool_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    tool = _get_tool(db, tool_id)
    if tool.kind == 'xhs_custom':
        # @doc REQ-035：只探测第三方网关凭据与采集账号可用性，不取回任何登录凭据
        message, status = xhs_custom.check_service(dict(tool.config or {}))
        tool.status = status
        tool.success = 100 if status == "ok" else 0
        if status == "ok":
            tool.last_run = utcnow()
        db.commit()
        db.refresh(tool)
        return ok(_tool_out(tool), message)
    if tool.content_type == "comment":
        fail("评论采集尚未实现，不能执行评论工具探测", status=400)
    config = dict(tool.config or {})
    channel = search_catalog.CHANNELS.get(tool.platform or "") or {}
    endpoint = (config.get("endpoints") or {}).get("search") or channel.get("endpoint")
    # @doc REQ-012 R6：没有可用的搜索端点就不探测
    if not endpoint:
        fail("该工具未配置搜索端点", status=400)
    api_key = (settings.TIKHUB_API_KEY or "").strip()
    # @doc REQ-012 R3：未配置密钥时不发请求
    if not api_key:
        tool.status = "down"
        tool.success = 0
        db.commit()
        db.refresh(tool)
        return ok(_tool_out(tool), "未配置")
    base_url = (config.get("baseUrl") or "").strip()
    if base_url in ("", "https://", "http://"):
        base_url = "https://api.tikhub.io"
    # @doc REQ-012 R1/R2/R5：真实探测一次搜索端点，只回写状态、成功率与最近运行
    result = probe_search(
        base_url,
        api_key,
        endpoint,
        channel.get("keywordParam") or "keyword",
        channel.get("probe"),
    )
    tool.status = result.status
    tool.success = 100 if result.ok else 0
    if result.ok:
        tool.last_run = utcnow()
    db.commit()
    db.refresh(tool)
    return ok(_tool_out(tool), result.message)
