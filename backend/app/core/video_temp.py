"""REQ-037：视频拆解临时目录的创建、统一清理出口与兜底扫描。

临时目录只放下载的视频与分析中间产物，任务结束一律删除；进程崩溃靠启动扫描与 TTL 兜底。
日志只记数量与重试次数，不写临时路径，也不写带签名的直链。
"""

import logging
import shutil
import tempfile
from pathlib import Path
from threading import Lock
from time import sleep, time
from uuid import uuid4

from app.core.config import settings
from app.core.responses import fail

logger = logging.getLogger(__name__)

CLEANUP_RETRIES = 3
RETRY_BASE_SECONDS = 0.5

_guard = Lock()
_processes: dict[str, set] = {}
_pending: list[Path] = []


def root() -> Path:
    configured = (settings.VIDEO_TEMP_ROOT or "").strip()
    return Path(configured) if configured else Path(tempfile.gettempdir()) / "glint-video"


def _dirs() -> list[Path]:
    base = root()
    if not base.is_dir():
        return []
    return [path for path in base.iterdir() if path.is_dir()]


def total_bytes() -> int:
    total = 0
    for directory in _dirs():
        for item in directory.rglob("*"):
            try:
                if item.is_file():
                    total += item.stat().st_size
            except OSError:
                continue
    return total


def create_dir() -> Path:
    """建任务专属目录（UUID 命名）；容量超限直接拒绝新任务。"""
    base = root()
    base.mkdir(parents=True, exist_ok=True)
    sweep_expired()
    if total_bytes() > settings.VIDEO_TEMP_MAX_TOTAL_BYTES:
        fail("视频临时目录容量超限，请稍后重试", status=503)
    path = base / uuid4().hex
    path.mkdir()
    return path


def track(directory: Path, process) -> None:
    """登记仍在使用该目录的子进程，删除前先结束它们（Windows 上被占用会删不掉）。"""
    with _guard:
        _processes.setdefault(str(directory), set()).add(process)


def untrack(directory: Path, process) -> None:
    with _guard:
        processes = _processes.get(str(directory))
        if processes:
            processes.discard(process)
            if not processes:
                _processes.pop(str(directory), None)


def _terminate(directory: Path) -> None:
    with _guard:
        processes = _processes.pop(str(directory), set())
    for process in processes:
        try:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
        except Exception:
            try:
                process.kill()
            except Exception:
                logger.warning("临时视频目录的子进程未能结束")


def cleanup(directory: Path) -> None:
    """唯一清理出口：先结束子进程，再指数退避重试删除，仍失败记入待清理并告警。"""
    _terminate(directory)
    if not directory.exists():
        return
    for attempt in range(CLEANUP_RETRIES):
        try:
            shutil.rmtree(directory)
            return
        except OSError:
            logger.warning("临时视频目录删除失败，第 %s 次重试", attempt + 1)
            sleep(RETRY_BASE_SECONDS * 2 ** attempt)
    with _guard:
        _pending.append(directory)
    logger.error("临时视频目录删除失败，已记入待清理队列，共 %s 项", len(_pending))


def sweep_expired() -> int:
    """TTL 兜底：删除超过 TTL 的目录，并重试待清理队列。"""
    removed = 0
    deadline = time() - settings.VIDEO_TEMP_TTL_MINUTES * 60
    for directory in _dirs():
        try:
            if directory.stat().st_mtime < deadline:
                cleanup(directory)
                removed += 1
        except OSError:
            continue
    with _guard:
        pending, _pending[:] = list(_pending), []
    for directory in pending:
        cleanup(directory)
    return removed


def sweep_all() -> int:
    """启动扫描：清空临时根目录下的全部任务目录。"""
    removed = 0
    for directory in _dirs():
        cleanup(directory)
        removed += 1
    with _guard:
        _pending.clear()
    return removed
