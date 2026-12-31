"""REQ-037：本地 ffprobe/ffmpeg 分析与抽帧拼图。

子进程统一登记到任务临时目录，删除目录前由 video_temp 先结束它们（Windows 上被占用会删不掉）。
命令参数不含直链，日志与报错不回显路径。
"""

import base64
import json
import re
import subprocess
from math import ceil
from pathlib import Path
from time import monotonic

from app.core import video_temp
from app.core.config import settings
from app.core.responses import fail

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"
CUT_THRESHOLD = 0.30
MAX_CUTS = 200
SHEET_COLUMNS = 3
SHEET_CELLS = SHEET_COLUMNS * SHEET_COLUMNS
FIRST3_TIMES = (0.5, 1.5, 2.5)


def _number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fps(value) -> float | None:
    if isinstance(value, str) and "/" in value:
        numerator, _, denominator = value.partition("/")
        rate = _number(numerator)
        divisor = _number(denominator)
        return round(rate / divisor, 3) if rate and divisor else None
    return _number(value)


def _run(args: list[str], directory: Path, deadline: float) -> tuple[str, str]:
    remaining = deadline - monotonic()
    if remaining <= 0:
        fail("视频分析超时", status=504)
    try:
        process = subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
        )
    except OSError:
        fail("未找到 ffmpeg 或 ffprobe，请先安装后重试", status=500)
    video_temp.track(directory, process)
    try:
        out, err = process.communicate(timeout=remaining)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        fail("视频分析超时", status=504)
    finally:
        video_temp.untrack(directory, process)
    if process.returncode != 0:
        fail("视频分析失败，请确认视频文件完整", status=502)
    return out, err


def probe(path: Path, directory: Path, deadline: float) -> dict:
    """ffprobe 元数据：容器、编码、分辨率、帧率、码率、时长。"""
    out, _ = _run(
        [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        directory, deadline,
    )
    try:
        data = json.loads(out)
    except ValueError:
        fail("视频元数据解析失败", status=502)
    container = data.get("format") if isinstance(data.get("format"), dict) else {}
    streams = data.get("streams") if isinstance(data.get("streams"), list) else []
    video = next((item for item in streams if isinstance(item, dict) and item.get("codec_type") == "video"), None)
    audio = next((item for item in streams if isinstance(item, dict) and item.get("codec_type") == "audio"), None)
    if video is None:
        fail("视频文件没有视频流", status=502)
    return {
        "duration": _number(container.get("duration")) or _number(video.get("duration")),
        "meta": {
            "容器": container.get("format_name"),
            "大小（字节）": _number(container.get("size")),
            "总码率": _number(container.get("bit_rate")),
            "视频": {
                "编码": video.get("codec_name"), "规格": video.get("profile"),
                "宽": video.get("width"), "高": video.get("height"),
                "帧率": _fps(video.get("avg_frame_rate")), "像素格式": video.get("pix_fmt"),
                "码率": _number(video.get("bit_rate")),
            },
            "音频": None if audio is None else {
                "编码": audio.get("codec_name"), "采样率": _number(audio.get("sample_rate")),
                "声道": audio.get("channels"), "码率": _number(audio.get("bit_rate")),
            },
        },
    }


def cuts(path: Path, directory: Path, deadline: float) -> list[float]:
    """场景切点：select 过滤场景变化后由 showinfo 输出 pts_time。"""
    _, err = _run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-an",
         "-vf", f"select='gt(scene,{CUT_THRESHOLD})',showinfo", "-f", "null", "-"],
        directory, deadline,
    )
    times = [float(value) for value in re.findall(r"pts_time:([0-9]+(?:\.[0-9]+)?)", err)]
    return times[:MAX_CUTS]


def volume(path: Path, directory: Path, deadline: float) -> dict:
    """音量：volumedetect 的 mean_volume 与 max_volume（dB）。"""
    _, err = _run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "volumedetect", "-f", "null", "-"],
        directory, deadline,
    )
    mean = re.search(r"mean_volume:\s*(-?[0-9.]+) dB", err)
    peak = re.search(r"max_volume:\s*(-?[0-9.]+) dB", err)
    return {"平均": float(mean.group(1)) if mean else None, "最大": float(peak.group(1)) if peak else None}


def frame_times(duration: float | None) -> list[float]:
    """前 3 秒密抽（0.5 / 1.5 / 2.5 秒），之后每 5 秒 1 帧；超出帧数预算时放大间隔。"""
    head = [moment for moment in FIRST3_TIMES if duration is None or moment < duration]
    budget = max(0, settings.VIDEO_FRAME_MAX_COUNT - len(head))
    step = max(1, settings.VIDEO_FRAME_INTERVAL)
    tail: list[float] = []
    if duration and duration > step and budget:
        while True:
            tail = [float(moment) for moment in range(step, ceil(duration), step) if moment > FIRST3_TIMES[-1]]
            if len(tail) <= budget:
                break
            step += max(1, settings.VIDEO_FRAME_INTERVAL)
    return head + tail


def frames(path: Path, directory: Path, out_dir: Path, times: list[float], deadline: float) -> list[Path]:
    """按时间点抽帧并拼成不超过上限宽度的 3×3 拼图，返回拼图路径。"""
    if not times:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    cell = max(64, settings.VIDEO_SHEET_MAX_WIDTH // SHEET_COLUMNS)
    for index, moment in enumerate(times, start=1):
        _run(
            [FFMPEG, "-hide_banner", "-nostats", "-y", "-ss", f"{moment:.3f}", "-i", str(path), "-frames:v", "1",
             "-vf", f"scale={cell}:{cell}:force_original_aspect_ratio=decrease", "-q:v", "4",
             str(out_dir / f"{index:03d}.jpg")],
            directory, deadline,
        )
    _run(
        [FFMPEG, "-hide_banner", "-nostats", "-y", "-start_number", "1", "-i", str(out_dir / "%03d.jpg"),
         "-vf", f"tile={SHEET_COLUMNS}x{SHEET_COLUMNS}", "-q:v", "4", str(out_dir / "sheet_%d.jpg")],
        directory, deadline,
    )
    sheets = sorted(out_dir.glob("sheet_*.jpg"))
    if not sheets:
        fail("抽帧拼图生成失败", status=502)
    return sheets


def data_url(path: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode()
