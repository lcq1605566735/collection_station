from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.responses import fail
from app.core.xhs_note import IMAGE_DIR, download_images, fetch_note, safe_video_url, validate_url
from app.models.material import Material, MaterialMedia, MaterialVideo


def video_fields(material: Material) -> dict:
    if material.video is None:
        return {}
    return {"isVideo": True, "videoUrl": safe_video_url(material.video.video_url)}


class ViralImport(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    url: str = Field(min_length=1, max_length=1024)


def _existing(db: Session, note_id: str, url: str) -> Material | None:
    match = MaterialMedia.viral_note_id == note_id if note_id else MaterialMedia.source_url == url
    return db.scalar(select(Material).join(Material.media).where(match, MaterialMedia.viral_note_id.is_not(None)))


def import_note(db: Session, url: str) -> Material:
    requested_id = validate_url(url)
    existing = _existing(db, requested_id, url)
    if existing:
        return existing

    note = fetch_note(db, url)
    note_id = note["note_id"]
    if requested_id and requested_id != note_id:
        fail("返回的笔记与链接不匹配", status=502)
    if not requested_id:
        existing = _existing(db, note_id, url)
        if existing:
            return existing

    cover = note["cover_url"]
    images = note["images"]
    urls = list(dict.fromkeys(u for u in [cover, *images] if u))
    files = download_images(urls) if urls else {}
    try:
        # 复用审核入库或手工补录的笔记，保留素材 ID、评论、标签与个人标记。
        paths = [f"https://www.xiaohongshu.com/{path}/{note_id}" for path in ("explore", "discovery/item")]
        material = db.scalar(select(Material).where(
            Material.platform == "xhs", Material.content_type == "article",
            (Material.url == url) | Material.url.in_(paths) | (Material.url.like(paths[0] + "?%"))
            | (Material.url.like(paths[1] + "?%")),
        ).order_by(Material.id))
        if material is None:
            # 审核与采集按标准原文 URL 去重；含分享参数的提交链接单独保存。
            material = Material(platform="xhs", content_type="article", url=paths[0])
            db.add(material)
        material.title = note["title"][:512]
        material.content = note["content"]
        material.author = (note["author"] or "")[:256]
        material.stats_likes = note["likes"]
        material.stats_comments = note["comments"]
        material.stats_shares = note["shares"]
        material.cover_url = files.get(cover)
        material.media = MaterialMedia(
            viral_note_id=note_id, source_url=url, collects=note["collects"], cover_source=cover,
            images=[{"source": src, "url": files[src]} for src in images],
        )
        if note.get("is_video"):
            material.video = MaterialVideo(video_url=safe_video_url(note.get("video_url")))
        db.commit()
        return material
    except Exception as exc:
        db.rollback()
        for local in set(files.values()):
            (IMAGE_DIR / Path(local).name).unlink(missing_ok=True)
        if isinstance(exc, IntegrityError):
            existing = _existing(db, note_id, url)
            if existing:
                return existing
        raise
