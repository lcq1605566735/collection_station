"""API Key 管理与对外接口清单（api.md 第 8 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_perm
from app.core.responses import fail, ok
from app.core.security import api_key_prefix, generate_api_key, hash_api_key
from app.models.api_key import ApiKey
from app.models.user import User

router = APIRouter(tags=["api-keys"])

# @doc api.md 第 8 节：原型页面已声明的 scope 枚举
SCOPES = ("materials.read", "materials.count", "materials.write", "batches.read")

# @doc api.md 第 8 节「对外开放接口（原型已定义）」，取值同 assets/data.js 的 DB.apiEndpoints
OPEN_ENDPOINTS = [
    {
        "method": "GET",
        "path": "/api/v1/materials",
        "scope": "materials.read",
        "desc": "分页查询素材库",
        "params": "keyword, platform, tag, page, size",
    },
    {
        "method": "GET",
        "path": "/api/v1/materials/{id}",
        "scope": "materials.read",
        "desc": "获取单条素材详情",
        "params": "-",
    },
    {
        "method": "GET",
        "path": "/api/v1/materials/count",
        "scope": "materials.count",
        "desc": "统计素材数量（按平台/标签/时间）",
        "params": "platform, tag, start, end",
    },
    {
        "method": "POST",
        "path": "/open/v1/viral/import",
        "scope": "materials.write",
        "desc": "导入小红书笔记到爆款库（可能产生查询费用）",
        "params": "JSON: {\"url\":\"小红书笔记链接\"}",
    },
]

# 原型 save-apikey 的默认值：限流 60/分钟、月度配额 18000
DEFAULT_RATE_LIMIT = 60
DEFAULT_QUOTA_TOTAL = 18000


class ApiKeyCreate(BaseModel):
    name: str
    owner: str | None = None
    # 原型表单里限流是文本框（占位符 60/分钟），这里整数与展示串都收
    rateLimit: int | str | None = None
    quotaTotal: int | None = None
    scope: list[str] = []


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _parse_rate_limit(value: int | str | None) -> int:
    if value is None:
        return DEFAULT_RATE_LIMIT
    if isinstance(value, int):
        limit = value
    else:
        matched = re.match(r"\s*(\d+)", value)
        if matched is None:
            fail("限流格式应为「60/分钟」或整数", status=400)
        limit = int(matched.group(1))
    if limit <= 0:
        fail("限流必须大于 0", status=400)
    return limit


def _normalize_scope(values: list[str]) -> list[str]:
    unknown = [item for item in values if item not in SCOPES]
    if unknown:
        fail(f"未知 scope：{'、'.join(unknown)}", status=400)
    return list(dict.fromkeys(values))


def _key_out(record: ApiKey, plain_key: str | None = None) -> dict:
    # @doc ADR-001：明文只在创建与轮换时返回，列表只给前缀掩码
    return {
        "id": record.id,
        "name": record.name,
        "key": plain_key or f"{record.key_prefix}••••",
        "owner": record.owner,
        "createdAt": _iso(record.created_at),
        "lastUsed": _iso(record.last_used),
        "status": record.status,
        "rateLimit": f"{record.rate_limit}/分钟",
        "scope": list(record.scope or []),
        "requests": record.requests,
        "errors": record.errors,
        "quota": {"total": record.quota_total, "used": record.quota_used},
    }


@router.get("/api-keys")
def list_api_keys(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    records = db.scalars(select(ApiKey).order_by(ApiKey.id)).all()
    return ok([_key_out(record) for record in records])


@router.post("/api-keys")
def create_api_key(
    body: ApiKeyCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    name = body.name.strip()
    if not name:
        fail("Key 名称不能为空", status=400)
    if body.quotaTotal is not None and body.quotaTotal < 0:
        fail("配额不能为负数", status=400)
    plain_key = generate_api_key()
    record = ApiKey(
        name=name,
        key_prefix=api_key_prefix(plain_key),
        key_hash=hash_api_key(plain_key),
        owner=(body.owner or "").strip() or None,
        status="active",
        rate_limit=_parse_rate_limit(body.rateLimit),
        scope=_normalize_scope(body.scope),
        quota_total=DEFAULT_QUOTA_TOTAL if body.quotaTotal is None else body.quotaTotal,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return ok(_key_out(record, plain_key=plain_key))


@router.post("/api-keys/{key_id}/rotate")
def rotate_api_key(
    key_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    record = db.get(ApiKey, key_id)
    if record is None:
        fail("API Key 不存在", status=404)
    # @doc api.md 第 8 节：新明文 key 返回一次，旧 Key 失效（hash 与前缀一并覆盖）
    plain_key = generate_api_key()
    record.key_prefix = api_key_prefix(plain_key)
    record.key_hash = hash_api_key(plain_key)
    db.commit()
    db.refresh(record)
    return ok(_key_out(record, plain_key=plain_key))


@router.get("/open-api/endpoints")
def list_open_endpoints(_: User = Depends(require_perm("tools.manage"))) -> dict:
    return ok([dict(item) for item in OPEN_ENDPOINTS])
