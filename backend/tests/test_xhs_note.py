import base64
import re

import httpx
import pytest
from sqlalchemy import select

from app.core import xhs_note
from app.core.responses import ApiError
from app.models.tool import Tool

NOTE_ID = "6789abcdef0123456789abcd"
URL = f"https://www.xiaohongshu.com/explore/{NOTE_ID}?xsec_token=abc%3D&source=web"
FIRST = "http://sns-webpic-qc.xhscdn.com/one?x=123"
SECOND = "https://sns-img-qc.xhscdn.com/two"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")


@pytest.mark.parametrize("url, expected", [
    (URL, NOTE_ID), (f"https://xiaohongshu.com/discovery/item/{NOTE_ID}", NOTE_ID),
    ("http://xhslink.com/a/Abc12", ""), ("https://xhslink.cn/abcXYZ", ""),
])
def test_validate_url(url, expected):
    assert xhs_note.validate_url(url) == expected


@pytest.mark.parametrize("url", [
    URL.replace(NOTE_ID, "123"), URL.replace(".com/", ".com.invalid/"),
    "https://xhslink.com@localhost/a/123", "https://xhslink.cn/", "file://xhslink.com/foo",
])
def test_bad_link_does_not_query(db, url):
    with pytest.raises(ApiError) as error:
        xhs_note.fetch_note(db, url)
    assert error.value.status == 400


def test_fetch_note(db, monkeypatch):
    note = {
        "id": NOTE_ID, "title": "标题", "desc": "第一行\n第二行", "user": {"nickname": "作者"},
        "liked_count": "12", "comments_count": 7, "collected_count": 3, "shared_count": "1",
        "image_list": [{"url": FIRST}, {"url_default": SECOND}], "cover_image_index": 1,
    }
    calls = []

    def request(self, req):
        calls.append(req)
        assert req.method == "GET"
        assert req.url.path == "/api/v1/xiaohongshu/app_v2/get_note_detail"
        assert req.url.host == "api.tikhub.io"
        assert req.url.params["share_text"] == URL
        assert req.headers["authorization"] == f"Bearer {xhs_note.settings.TIKHUB_API_KEY}"
        return httpx.Response(200, json={"code": 200, "data": {"code": 0, "data": [{"note_list": [note]}]}})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", request)
    assert xhs_note.fetch_note(db, URL) == {
        "note_id": NOTE_ID, "title": "标题", "content": "第一行\n第二行", "author": "作者",
        "likes": 12, "comments": 7, "collects": 3, "shares": 1, "cover_url": SECOND,
        "images": [FIRST, SECOND],
    }
    assert len(calls) == 1


def test_short_link_uses_returned_id_and_separate_cover(db, monkeypatch):
    note = {"note_id": NOTE_ID, "images_list": [{"url_size_large": FIRST}], "cover": {"url": SECOND}}
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda self, req: httpx.Response(
        200, json={"code": 200, "data": {"data": note}},
    ))
    result = xhs_note.fetch_note(db, "https://xhslink.cn/a/abc")
    assert result["note_id"] == NOTE_ID
    assert result["cover_url"] == SECOND
    assert result["images"] == [FIRST]
    with pytest.raises(ApiError, match="ID"):
        xhs_note.fetch_note(db, URL.replace(NOTE_ID, "a" * 24))


def test_video_stream_and_images():
    video = "https://sns-video-bd.xhscdn.com/stream.mp4?token=a%3D"
    streams = {"h265": [{"master_url": video + "2"}], "h264": [{"master_url": video}]}
    note = {"id": NOTE_ID, "video_info": {"media": {"stream": streams}}, "images_list": [FIRST, SECOND]}
    result = xhs_note._parse({"code": 200, "data": {"note_list": [note]}}, NOTE_ID)
    assert result["is_video"] and result["video_url"] == video
    assert result["images"] == [FIRST, SECOND]


@pytest.mark.parametrize("url, allowed", [
    ("https://sns-video-qc.xhscdn.com/v.mp4", True), (None, False),
    ("http://sns-video-qc.xhscdn.com/v.mp4", False), ("https://cdn.xhscdn.com.bad.example/v", False),
    ("https://fake@cdn.xhscdn.com/v", False), ("javascript:alert(1)", False),
])
def test_video_without_images(url, allowed):
    note = {"id": NOTE_ID, "type": "video", "video_url": url}
    result = xhs_note._parse({"code": 200, "data": note}, NOTE_ID)
    assert result["is_video"] and result["video_url"] == (url if allowed else None)
    assert result["images"] == [] and result["cover_url"] is None


def test_article_still_requires_images():
    with pytest.raises(ApiError, match="图片列表"):
        xhs_note._parse({"code": 200, "data": {"id": NOTE_ID}}, NOTE_ID)


def test_tool_and_key_required(db, monkeypatch):
    tool = db.scalar(select(Tool).where(Tool.platform == "xhs"))
    tool.enabled = False
    db.flush()
    with pytest.raises(ApiError, match="启用"):
        xhs_note.fetch_note(db, URL)
    tool.enabled = True
    db.flush()
    monkeypatch.setattr(xhs_note.settings, "TIKHUB_API_KEY", "")
    with pytest.raises(ApiError, match="密钥"):
        xhs_note.fetch_note(db, URL)


@pytest.mark.parametrize("payload", [{"code": 401}, {"code": 200, "data": {"data": []}}, {"code": 200, "data": {"success": False}}])
def test_upstream_failure(db, monkeypatch, payload):
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda self, req: httpx.Response(200, json=payload))
    with pytest.raises(ApiError) as error:
        xhs_note.fetch_note(db, URL)
    assert error.value.status == 502


@pytest.fixture
def images(tmp_path, monkeypatch):
    monkeypatch.setattr(xhs_note, "IMAGE_DIR", tmp_path)
    calls = []

    def request(self, req):
        assert req.url.scheme == "https"
        assert "authorization" not in req.headers
        calls.append(req.url.path)
        if req.url.path == "/redirect":
            return httpx.Response(302, headers={"Location": SECOND})
        if req.url.path == "/timeout":
            raise httpx.ReadTimeout("timeout")
        content = {"/invalid": b"<html>", "/large": PNG * 2}.get(req.url.path, PNG)
        return httpx.Response(200, headers={"content-type": "image/png"}, content=content)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", request)
    return calls


def test_download_once_and_map_original_urls(images, tmp_path):
    result = xhs_note.download_images([FIRST, SECOND, FIRST])
    assert images == ["/one", "/two"]
    assert list(result) == [FIRST, SECOND]
    assert len(set(result.values())) == 2
    for link in result.values():
        assert re.fullmatch(r"/assets/viral/[a-f0-9]{32}\.png", link)
        assert (tmp_path / link.split("/")[-1]).read_bytes() == PNG


@pytest.mark.parametrize("bad", ["https://localhost/x", "https://a.xhscdn.com.invalid/test", "https://fake@a.xhscdn.com/image"])
def test_untrusted_host(images, bad):
    with pytest.raises(ApiError):
        xhs_note.download_images([bad])
    assert not images


@pytest.mark.parametrize("path", ["redirect", "timeout", "invalid", "large"])
def test_failed_download_cleans_up(images, tmp_path, path, monkeypatch):
    monkeypatch.setattr(xhs_note, "MAX_BYTES", len(PNG))
    with pytest.raises(ApiError) as error:
        xhs_note.download_images([FIRST, f"https://a.xhscdn.com/{path}"])
    assert error.value.status == (504 if path == "timeout" else 502)
    assert images == ["/one", f"/{path}"]
    assert not list(tmp_path.iterdir())
