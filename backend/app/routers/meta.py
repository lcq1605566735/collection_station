"""元数据（api.md 第 4 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。
权限点定义复用 app.core.deps.PERM_DEFS。"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import PERM_DEFS, get_current_user, require_perm
from app.core.responses import ok
from app.models.material import Material
from app.models.platform import Platform
from app.models.tag import Tag
from app.models.user import User

router = APIRouter(tags=["meta"])


@router.get("/meta/platforms")
def list_platforms(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    records = db.scalars(select(Platform).order_by(Platform.sort_order, Platform.id)).all()
    return ok(
        [
            {
                "id": record.id,
                "name": record.name,
                "short": record.short,
                "color": record.color,
                "tint": record.tint,
                "kinds": list(record.kinds or []),
                # @doc REQ-001 验收：active 已接入 / reserved 待接入
                "status": record.status,
            }
            for record in records
        ]
    )


@router.get("/meta/tags")
def list_tags(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    # tags 表没有 count 列，数量按 materials.tags 实时统计
    counts: dict[str, int] = {}
    for tags in db.scalars(select(Material.tags)).all():
        for name in tags or []:
            counts[name] = counts.get(name, 0) + 1
    dictionary = db.scalars(select(Tag).order_by(Tag.name)).all()
    names = list(dict.fromkeys([*(record.name for record in dictionary), *sorted(counts)]))
    return ok([{"name": name, "count": counts.get(name, 0)} for name in names])


@router.get("/meta/permissions")
def list_permissions(_: User = Depends(require_perm("users.manage"))) -> dict:
    return ok([dict(item) for item in PERM_DEFS])
