"""对外开放接口（api.md 第 8 节）。路径相对 /open/v1 书写，基址由 main.py 统一挂载。
包络用 app.core.responses.open_page；调用计数、配额与限流在本域维护。"""

import time
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.responses import ApiError, fail, open_page
from app.core.viral import ViralImport, import_note, video_fields
from app.core.security import hash_api_key
from app.models.api_key import ApiKey
from app.models.material import Material

router = APIRouter(tags=["open-api"])

_bearer = HTTPBearer(auto_error=False)

WINDOW_SECONDS = 60
# key_id -> (窗口起点 epoch 秒, 窗口内已用次数)；单进程内存计数，不引入 Redis
_WINDOWS: dict[int, tuple[int, int]] = {}


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _material_out(material: Material) -> dict:
    return {
        "id": material.id,
        "platform": material.platform,
        "type": material.content_type,
        "cover": material.cover,
        "title": material.title,
        "author": material.author,
        "tags": list(material.tags or []),
        "content": material.content,
        "url": material.url,
        "note": material.note,
        "batch": material.batch,
        "stats": {
            "likes": material.stats_likes,
            "comments": material.stats_comments,
            "shares": material.stats_shares,
        },
        "collectedAt": _iso(material.collected_at),
        "starred": material.starred,
    }


def _window(record: ApiKey) -> tuple[int, int]:
    now = int(time.time())
    start = now - now % WINDOW_SECONDS
    stored_start, used = _WINDOWS.get(record.id, (start, 0))
    if stored_start != start:
        return start, 0
    return start, used


def _rate_limit_out(record: ApiKey) -> dict:
    start, used = _window(record)
    return {
        "limit": record.rate_limit,
        "reset": start + WINDOW_SECONDS,
        "remaining": max(0, record.rate_limit - used),
    }


def _charge(db: Session, record: ApiKey, *, error: bool = False, served: bool = False) -> None:
    """调用计数口径：每次鉴权通过的调用 requests+1；出错 errors+1；真正被服务 quota_used+1。"""
    record.requests += 1
    if error:
        record.errors += 1
    if served:
        record.quota_used += 1
    record.last_used = utcnow()
    db.commit()


def _guard(db: Session, record: ApiKey) -> None:
    start, used = _window(record)
    if used >= record.rate_limit:
        _charge(db, record, error=True)
        fail("超出限流，请稍后重试", status=429)
    # quota_total 为 0 表示不限额，与页面「∞」一致
    if record.quota_total > 0 and record.quota_used >= record.quota_total:
        _charge(db, record, error=True)
        fail("配额已用尽", status=429)
    _WINDOWS[record.id] = (start, used + 1)


def require_open_key(scope: str) -> Callable[..., ApiKey]:
    """对外鉴权与准入：缺 Key 或未知 Key 401；已吊销 403；scope 不足 403；限流或配额超限 429。
    与 app.core.deps.require_api_key 的差别是吊销返回 403，计数也在本依赖内落库。"""

    def dependency(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
        db: Session = Depends(get_db),
    ) -> ApiKey:
        if credentials is None or credentials.scheme.lower() != "bearer":
            fail("缺少 API Key", status=401)
        record = db.scalar(
            select(ApiKey).where(ApiKey.key_hash == hash_api_key(credentials.credentials))
        )
        if record is None:
            fail("API Key 无效", status=401)
        if record.status != "active":
            fail("API Key 已吊销", status=403)
        if scope not in (record.scope or []):
            _charge(db, record, error=True)
            fail(f"API Key 未授权 scope：{scope}", status=403)
        _guard(db, record)
        return record

    return dependency


def _tag_hit(tags, tag: str | None) -> bool:
    if not tag or tag == "all":
        return True
    return tag in list(tags or [])


def _matches(material: Material, keyword: str, tag: str | None) -> bool:
    """tags 为 JSON 列（默认 ensure_ascii 序列化），SQL 侧无法可靠匹配中文，
    关键词与标签同素材库一样在应用层比对。"""
    tags = list(material.tags or [])
    if not _tag_hit(tags, tag):
        return False
    if not keyword:
        return True
    haystack = " ".join(
        [
            material.title or "",
            material.author or "",
            material.content or "",
            material.note or "",
            " ".join(tags),
        ]
    ).lower()
    return keyword in haystack


def _parse_time(value: str, end_of_day: bool) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        fail("时间格式应为 ISO 8601，如 2026-12-01 或 2026-12-01T00:00:00", status=400)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    if end_of_day and len(value) == 10:
        parsed = parsed + timedelta(days=1) - timedelta(microseconds=1)
    return parsed


def _apply_time(stmt, start: str | None, end: str | None):
    if start:
        stmt = stmt.where(Material.collected_at >= _parse_time(start, False))
    if end:
        stmt = stmt.where(Material.collected_at <= _parse_time(end, True))
    return stmt


@router.post("/viral/import")
def import_viral(payload: ViralImport, db: Session = Depends(get_db),
                 record: ApiKey = Depends(require_open_key("materials.write"))) -> dict:
    try:
        material = import_note(db, payload.url)
    except ApiError:
        db.rollback()
        _charge(db, record, error=True)
        raise
    _charge(db, record, served=True)
    # 写入权限不授予内部备注、收藏状态和审核记录的读取权限。
    data = {
        "id": material.id, "viral": True, "platform": material.platform,
        "url": payload.url, "title": material.title, "content": material.content,
        "author": material.author, "coverUrl": material.cover_url,
        "images": [image["url"] for image in material.media.images],
        **video_fields(material),
        "stats": {"likes": material.stats_likes, "comments": material.stats_comments,
                  "shares": material.stats_shares, "collects": material.media.collects},
    }
    return {"code": 0, "data": data, "rate_limit": _rate_limit_out(record)}


@router.get("/materials")
def list_materials(
    keyword: str | None = None,
    platform: str | None = None,
    tag: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    record: ApiKey = Depends(require_open_key("materials.read")),
) -> dict:
    stmt = select(Material)
    if platform and platform != "all":
        stmt = stmt.where(Material.platform == platform)
    keyword = (keyword or "").strip().lower()
    rows = [
        material
        for material in db.scalars(
            stmt.order_by(Material.collected_at.desc(), Material.id.desc())
        ).all()
        if _matches(material, keyword, tag)
    ]
    start = (page - 1) * size
    _charge(db, record, served=True)
    return open_page(
        [_material_out(material) for material in rows[start : start + size]],
        len(rows),
        page,
        size,
        _rate_limit_out(record),
    )


# @doc api.md 第 8 节：/materials/count 必须先于 /materials/{id} 声明，避免路径被详情路由吃掉
@router.get("/materials/count")
def count_materials(
    platform: str | None = None,
    tag: str | None = None,
    start: str | None = None,
    end: str | None = None,
    db: Session = Depends(get_db),
    record: ApiKey = Depends(require_open_key("materials.count")),
) -> dict:
    stmt = select(Material.platform, Material.tags)
    if platform and platform != "all":
        stmt = stmt.where(Material.platform == platform)
    stmt = _apply_time(stmt, start, end)
    counter = Counter(name for name, tags in db.execute(stmt).all() if _tag_hit(tags, tag))
    items = [
        {"platform": name, "count": count}
        for name, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    ]
    _charge(db, record, served=True)
    return open_page(items, sum(counter.values()), 1, len(items), _rate_limit_out(record))


@router.get("/materials/{material_id}")
def get_material(
    material_id: int,
    db: Session = Depends(get_db),
    record: ApiKey = Depends(require_open_key("materials.read")),
) -> dict:
    material = db.get(Material, material_id)
    if material is None:
        _charge(db, record, error=True)
        fail("素材不存在", status=404)
    _charge(db, record, served=True)
    return open_page([_material_out(material)], 1, 1, 1, _rate_limit_out(record))
