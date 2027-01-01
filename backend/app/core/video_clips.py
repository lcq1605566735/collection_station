"""REQ-039：拆解片段的截取、读取与清理。

片段是从原视频真实截取的小文件，落在持久化目录（默认 var/clips/<32 位随机目录>），随拆解结果保留；
原视频仍在临时目录里，用完即删。日志与报错不回显路径。
"""

import logging
import re
import shutil
from math import ceil
from pathlib import Path
from time import monotonic
from uuid import uuid4

from sqlalchemy import select

from app.core import video_analyze
from app.core.config import settings
from app.core.responses import ApiError
from app.models.material import MaterialBreakdown

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DIR_RE = re.compile(r"^[0-9a-f]{32}$")
FILE_RE = re.compile(r"^[0-9a-f]{32}/(?:first3|seg-\d{3})\.mp4$")


def root() -> Path:
    configured = (settings.VIDEO_CLIP_ROOT or "").strip()
    return Path(configured) if configured else PROJECT_ROOT / "var" / "clips"


def create_dir() -> Path:
    base = root()
    base.mkdir(parents=True, exist_ok=True)
    path = base / uuid4().hex
    path.mkdir()
    return path


def filename(key) -> str:
    return "first3.mp4" if key == "first3" else f"seg-{int(key):03d}.mp4"


def ranges(duration: float) -> list[tuple]:
    """与拆解结果的片段区间一致：开头 3 秒，加每 5 秒一段。"""
    head = [("first3", 0.0, min(3.0, duration))]
    return head + [(index, float(start), min(start + 5, duration)) for index, start in enumerate(range(0, ceil(duration), 5))]


def cut(video: Path, directory: Path, out_dir: Path, key, start: float, end: float, deadline: float) -> bool:
    """用 ffmpeg 截取一个片段；失败或超时返回 False，不抛错。"""
    target = out_dir / filename(key)
    try:
        video_analyze.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-y", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
             "-i", str(video), "-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(target)],
            directory, deadline,
        )
    except ApiError:
        target.unlink(missing_ok=True)
        return False
    return target.is_file()


def cut_all(video: Path, directory: Path, out_dir: Path, duration: float, deadline: float) -> tuple[dict, str]:
    """按顺序截取片段，返回（键到相对路径的映射，未截取时的原因）。单个失败就停，已截取的保留。"""
    items = ranges(duration)
    limit = settings.VIDEO_CLIP_MAX_COUNT
    files: dict = {}
    note = ""
    for position, (key, start, end) in enumerate(items[:limit]):
        if not cut(video, directory, out_dir, key, start, end, deadline):
            note = f"片段截取在第 {position + 1} 个片段中断"
            break
        files[str(key)] = f"{out_dir.name}/{filename(key)}"
    else:
        if len(items) > limit:
            note = f"片段数超过上限 {limit}，只截取了前 {limit} 个"
    return files, note


def resolve(relative) -> Path | None:
    """按拆解结果登记的相对路径取文件，路径不合法或文件不存在返回 None。"""
    if not isinstance(relative, str) or not FILE_RE.match(relative):
        return None
    path = root() / relative
    return path if path.is_file() else None


def remove(directory: Path) -> None:
    shutil.rmtree(directory, ignore_errors=True)


def _dirs(files) -> set[str]:
    if not isinstance(files, dict):
        return set()
    names = set()
    for value in files.values():
        if isinstance(value, str) and "/" in value and DIR_RE.match(value.split("/", 1)[0]):
            names.add(value.split("/", 1)[0])
    return names


def remove_files(files) -> None:
    for name in _dirs(files):
        remove(root() / name)


def sweep_orphans(db) -> int:
    """清理没有任何拆解结果引用的片段目录，返回删除数量。"""
    base = root()
    if not base.is_dir():
        return 0
    referenced: set[str] = set()
    for (clips,) in db.execute(select(MaterialBreakdown.clips)).all():
        referenced |= _dirs(clips.get("files") if isinstance(clips, dict) else None)
    removed = 0
    for path in base.iterdir():
        if path.is_dir() and path.name not in referenced:
            remove(path)
            removed += 1
    return removed
