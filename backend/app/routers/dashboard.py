"""概览统计（api.md 第 4 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。"""

from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.deps import require_perm
from app.core.responses import ok
from app.models.material import Material
from app.models.platform import Platform
from app.models.tool import Tool
from app.models.user import User

router = APIRouter(tags=["dashboard"])

WEEK_DAYS = 7


def _alerts(db: Session) -> list[str]:
    """提示文案由真实状态生成：渠道待接入、工具状态异常。"""
    alerts: list[str] = []
    reserved = db.scalars(
        select(Platform).where(Platform.status == "reserved").order_by(Platform.sort_order)
    ).all()
    if reserved:
        names = "、".join(platform.name for platform in reserved)
        alerts.append(f"{names} 渠道待接入，本轮只保留渠道入口。")
    abnormal = db.scalars(select(Tool).where(Tool.status != "ok").order_by(Tool.id)).all()
    if abnormal:
        detail = "、".join(f"{tool.name}（{tool.status}）" for tool in abnormal)
        alerts.append(f"{len(abnormal)} 个工具状态异常：{detail}，建议查看工具状态。")
    return alerts


@router.get("/dashboard/overview")
def overview(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("library.view")),
) -> dict:
    today = utcnow().date()
    week_start = today - timedelta(days=today.weekday())
    days = Counter(
        collected_at.date()
        for collected_at in db.scalars(select(Material.collected_at)).all()
        if collected_at is not None
    )
    weekly = [
        {"label": day.strftime("%m-%d"), "value": days.get(day, 0)}
        for day in (today - timedelta(days=offset) for offset in range(WEEK_DAYS - 1, -1, -1))
    ]
    distribution = db.execute(
        select(Material.platform, func.count(Material.id))
        .group_by(Material.platform)
        .order_by(func.count(Material.id).desc(), Material.platform)
    ).all()
    return ok(
        {
            "materialTotal": sum(days.values()),
            "todayCollected": days.get(today, 0),
            "weeklyGrowth": sum(count for day, count in days.items() if day >= week_start),
            "weekly": weekly,
            "platformDist": [{"id": platform, "count": count} for platform, count in distribution],
            # @doc ADR-001：批次本轮未实现，批次计数返回 0、recentBatches 返回空、successRate 返回 null
            "runningBatches": 0,
            "pausedBatches": 0,
            "recentBatches": [],
            "successRate": None,
            "alerts": _alerts(db),
        }
    )
