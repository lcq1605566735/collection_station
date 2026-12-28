"""REQ-031：小红书笔记详情及本地图片。"""

import re
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.responses import fail
from app.core.tikhub import PROBE_TIMEOUT
from app.models.tool import Tool

DETAIL_PATH = '/api/v1/xiaohongshu/app_v2/get_note_detail'
IMAGE_DIR = Path(__file__).resolve().parents[3] / 'assets' / 'viral'
MAX_BYTES = 12 * 1024 * 1024
MAX_IMAGES = 50
NOTE_ID = r'[a-f0-9]{24}'


def _split(url: str):
    if isinstance(url, str) and not re.search(r'[\s\\\x00-\x1f\x7f]', url):
        try:
            parts = urlsplit(url)
            if parts.scheme in ('http', 'https') and parts.netloc.isascii():
                return parts
        except ValueError:
            pass
    fail('链接格式无效')


def validate_url(url: str) -> str:
    parts = _split(url)
    host = parts.netloc.lower()
    if re.fullmatch(r'(?:www\.)?xhslink\.(?:com|cn)', host):
        if re.fullmatch(r'/(?:[a-zA-Z0-9_-]+/)?[a-zA-Z0-9_-]+/?', parts.path):
            return ''
    if host in ('xiaohongshu.com', 'www.xiaohongshu.com', 'm.xiaohongshu.com'):
        match = re.fullmatch(rf'/(?:explore|discovery/item|search_result|user/profile/{NOTE_ID})/({NOTE_ID})/?', parts.path, re.I)
        if match:
            return match[1].lower()
    fail('请输入有效的小红书笔记链接')


def _image_url(image) -> str:
    if isinstance(image, str) and image.strip():
        return image.strip()
    if isinstance(image, dict):
        for key in ('url_default', 'url_size_large', 'url', 'url_pre', 'original_url'):
            value = image.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        for info in image.get('info_list') or []:
            if isinstance(info, dict) and info.get('url'):
                return _image_url(info['url'])
    fail('小红书笔记图片地址缺失', status=502)


def safe_video_url(url) -> str | None:
    if isinstance(url, str) and re.fullmatch(
        r'https://(?:[a-z0-9-]+\.)+xhscdn\.com/[^\s\\\x00-\x1f\x7f]+', url, re.I | re.ASCII,
    ):
        return url
    return None


def _video_url(note: dict) -> str | None:
    for video in (note.get('video_info'), note.get('video'), note):
        if isinstance(video, str):
            if url := safe_video_url(video):
                return url
        if not isinstance(video, dict):
            continue
        media = video.get('media') or video
        streams = media.get('stream') if isinstance(media, dict) else None
        if isinstance(streams, dict):
            for codec in ('h264', 'h265', 'av1'):
                tracks = streams.get(codec) or []
                for track in tracks if isinstance(tracks, list) else [tracks]:
                    if not isinstance(track, dict):
                        continue
                    backups = track.get('backup_urls')
                    if not isinstance(backups, list):
                        backups = []
                    for candidate in (track.get('master_url'), track.get('url'), *backups):
                        if url := safe_video_url(candidate):
                            return url
        keys = ('video_url', 'play_url', 'master_url', 'videoUrl', 'playUrl')
        if video is not note:
            keys += ('url',)
        for key in keys:
            if url := safe_video_url(video.get(key)):
                return url
    return None


def _parse(payload: dict, expected: str) -> dict:
    if not isinstance(payload, dict) or payload.get('code') not in (200, '200'):
        fail('TikHub 笔记查询失败', status=502)
    data = payload.get('data')
    if not isinstance(data, dict) or data.get('success') is False or data.get('code') not in (None, 0, '0', 200, '200'):
        fail('小红书笔记无法访问', status=502)
    row = data.get('data', data)
    if isinstance(row, list):
        row = row[0] if row else None
    if not isinstance(row, dict):
        fail('未找到小红书笔记', status=502)
    notes = row.get('note_list', [row.get('note') or row])
    if not isinstance(notes, list) or not notes or not isinstance(notes[0], dict):
        fail('小红书笔记详情缺失', status=502)
    note = notes[0]
    note_id = str(note.get('id') or note.get('note_id') or '').lower()
    if not re.fullmatch(NOTE_ID, note_id) or (expected and expected != note_id):
        fail('小红书笔记 ID 无效或与链接不符', status=502)
    video_url = _video_url(note)
    is_video = note.get('type') == 'video' or note.get('note_type') == 'video' or any(
        note.get(key) for key in ('video_info', 'video', 'video_url', 'play_url', 'master_url', 'videoUrl', 'playUrl')
    ) or video_url is not None
    source = note.get('image_list') or note.get('images_list') or note.get('images') or []
    if not isinstance(source, list) or len(source) > MAX_IMAGES or (not source and not is_video):
        fail('小红书笔记图片列表为空或超出限制', status=502)
    images = [_image_url(image) for image in source]
    cover = note.get('cover_url') or note.get('cover') or note.get('cover_image')
    if not cover and images:
        index = int(note.get('cover_image_index') or 0)
        cover = images[index if 0 <= index < len(images) else 0]
    user = note.get('user') or note.get('user_info') or {}
    stats = note.get('interact_info') or {}

    def count(*keys):
        for key in keys:
            value = note.get(key, stats.get(key))
            if value not in (None, ''):
                try:
                    return max(0, int(value))
                except (TypeError, ValueError):
                    continue
        return 0

    content = str(note.get('desc') or note.get('content') or '').strip()
    return {
        'note_id': note_id,
        'title': str(note.get('title') or '').strip() or content[:200] or f'小红书笔记 {note_id}',
        'content': content,
        'author': str(user.get('nickname') or user.get('nick_name') or '').strip(),
        'likes': count('liked_count', 'like_count'),
        'comments': count('comments_count', 'comment_count'),
        'collects': count('collected_count', 'collect_count', 'collects_count'),
        'shares': count('shared_count', 'share_count'),
        'cover_url': _image_url(cover) if cover else None,
        **({'is_video': True, 'video_url': video_url} if is_video else {}),
        'images': images,
    }


def fetch_note(db: Session, url: str) -> dict:
    expected = validate_url(url)
    tool = db.scalar(select(Tool).where(
        Tool.enabled.is_(True), Tool.platform == 'xhs', Tool.content_type == 'article', Tool.kind == 'api',
    ).order_by(Tool.id).limit(1))
    if not tool:
        fail('请先启用小红书文章采集工具')
    key = (settings.TIKHUB_API_KEY or '').strip()
    if not key:
        fail('未配置 TikHub 密钥')
    base = str((tool.config or {}).get('baseUrl') or '').strip()
    if base in ('', 'https://', 'http://'):
        base = 'https://api.tikhub.io'
    if base.rstrip('/') != 'https://api.tikhub.io':
        fail('请检查小红书工具的 TikHub 接口地址')
    try:
        response = httpx.get(
            base.rstrip('/') + DETAIL_PATH, params={'share_text': url},
            headers={'Authorization': f'Bearer {key}'}, timeout=PROBE_TIMEOUT, follow_redirects=False,
        )
        response.raise_for_status()
        return _parse(response.json(), expected)
    except httpx.TimeoutException:
        fail('TikHub 笔记查询超时', status=504)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError, AttributeError, OverflowError):
        fail('TikHub 笔记查询失败或返回格式异常', status=502)


def _download(client: httpx.Client, url: str, deadline: float) -> tuple[bytearray, str]:
    parts = _split(url)
    if not re.fullmatch(r'(?:[a-z0-9-]+\.)+xhscdn\.com', parts.netloc.lower()):
        fail('笔记图片来源不受信任', status=502)
    target = parts._replace(scheme='https').geturl()
    body = bytearray()
    with client.stream('GET', target) as response:
        response.raise_for_status()
        mime = response.headers.get('content-type', '').split(';')[0].strip().lower()
        if int(response.headers.get('content-length', 0)) > MAX_BYTES:
            fail('笔记图片超过大小限制', status=502)
        for chunk in response.iter_bytes(65536):
            if monotonic() > deadline:
                fail('笔记图片下载超时', status=504)
            if len(body) + len(chunk) > MAX_BYTES:
                fail('笔记图片超过大小限制', status=502)
            body.extend(chunk)
    if mime == 'image/jpeg' and body.startswith(b'\xff\xd8\xff') and body.endswith(b'\xff\xd9'):
        return body, 'jpg'
    if mime == 'image/png' and body.startswith(b'\x89PNG\r\n\x1a\n') and body.endswith(b'IEND\xaeB`\x82'):
        return body, 'png'
    if mime == 'image/webp' and body[:4] == b'RIFF' and body[8:12] == b'WEBP' and int.from_bytes(body[4:8], 'little') == len(body) - 8:
        return body, 'webp'
    if mime == 'image/gif' and body.startswith((b'GIF87a', b'GIF89a')) and body.endswith(b';'):
        return body, 'gif'
    fail('笔记图片格式无效或文件不完整', status=502)


def download_images(urls: list[str]) -> dict[str, str]:
    if not urls or len(urls) > MAX_IMAGES + 1:
        fail('笔记图片数量无效', status=502)
    result = {}
    created = []
    deadline = monotonic() + 90
    try:
        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        with httpx.Client(timeout=15, follow_redirects=False, headers={'Accept-Encoding': 'identity'}) as client:
            for url in dict.fromkeys(urls):
                body, suffix = _download(client, url, deadline)
                path = IMAGE_DIR / f'{uuid4().hex}.{suffix}'
                with path.open('xb') as file:
                    created.append(path)
                    file.write(body)
                result[url] = f'/assets/viral/{path.name}'
        return result
    except Exception as exc:
        for path in created:
            path.unlink(missing_ok=True)
        if isinstance(exc, httpx.TimeoutException):
            fail('笔记图片下载超时', status=504)
        if isinstance(exc, (httpx.HTTPError, httpx.InvalidURL, ValueError, OSError)):
            fail('笔记图片下载或保存失败', status=502)
        raise
