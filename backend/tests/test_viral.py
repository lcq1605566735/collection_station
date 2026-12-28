from unittest.mock import Mock

import pytest
from sqlalchemy import select

from app.core import viral
from app.core.responses import fail
from app.models.material import Material
from app.routers import open_api


WEB = "/api/v1/viral/import"
OPEN = "/open/v1/viral/import"
NOTE_ID = "674abc0123456789abcdef01"
URL = f"https://www.xiaohongshu.com/explore/{NOTE_ID}"
COVER = "https://images.example.com/cover.jpg"
IMAGES = [f"https://images.example.com/{name}.jpg" for name in ("z", "a", "m")]
LOCAL = {url: f"/assets/viral/{NOTE_ID}/{url.rsplit('/', 1)[1]}" for url in [COVER, *IMAGES]}
STATS = {"likes": 1234, "comments": 56, "collects": 789, "shares": 0}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    open_api._WINDOWS.clear()
    fetch = Mock(return_value={
        "note_id": NOTE_ID, "title": "街角摄影", "content": "三张街景的拍摄过程",
        "author": "摄影手记", **STATS, "cover_url": COVER, "images": IMAGES.copy(),
    })
    download = Mock(side_effect=lambda urls: {url: LOCAL[url] for url in sorted(urls)})
    monkeypatch.setattr(viral, "fetch_note", fetch)
    monkeypatch.setattr(viral, "download_images", download)
    yield fetch, download
    open_api._WINDOWS.clear()


def _key_headers(client, auth_headers, scope):
    response = client.post(
        "/api/v1/api-keys", headers=auth_headers, json={"name": "爆款导入测试", "scope": [scope]}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['key']}"}


def _assert_material(item):
    assert item["viral"] is True
    assert "isVideo" not in item and "videoUrl" not in item
    assert item["platform"] == "xhs"
    assert item["title"] == "街角摄影"
    assert item["content"] == "三张街景的拍摄过程"
    assert item["author"] == "摄影手记"
    assert NOTE_ID in item["url"]
    assert item["stats"] == STATS
    assert item["coverUrl"] == LOCAL[COVER]
    assert item["images"] == [LOCAL[url] for url in IMAGES]


@pytest.mark.parametrize("endpoint", [WEB, OPEN])
def test_import_and_filter_viral_materials(client, auth_headers, endpoint):
    headers = auth_headers if endpoint == WEB else _key_headers(client, auth_headers, "materials.write")
    response = client.post(endpoint, headers=headers, json={"url": URL})
    assert response.status_code == 200
    assert response.json()["code"] == 0
    item = response.json()["data"]
    _assert_material(item)

    response = client.get("/api/v1/materials?viral=true", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert [row["id"] for row in data["items"]] == [item["id"]]
    _assert_material(data["items"][0])


@pytest.mark.parametrize("endpoint", [WEB, OPEN])
def test_video_import_and_read(client, auth_headers, offline, endpoint):
    fetch, download = offline
    video = "https://sns-video-bd.xhscdn.com/v.mp4?x=abc" if endpoint == WEB else None
    fetch.return_value.update(is_video=True, video_url=video)
    if not video:
        fetch.return_value.update(cover_url=None, images=[])
    headers = auth_headers if endpoint == WEB else _key_headers(client, auth_headers, "materials.write")
    item = client.post(endpoint, headers=headers, json={"url": URL}).json()["data"]
    detail = client.get(f"/api/v1/materials/{item['id']}", headers=auth_headers).json()["data"]
    listing = client.get("/api/v1/materials?viral=true&type=article", headers=auth_headers).json()["data"]
    assert detail["type"] == "article"
    for row in (item, detail, listing["items"][0]):
        assert row["isVideo"] is True and row["videoUrl"] == video
        assert row["images"] == ([LOCAL[url] for url in IMAGES] if video else [])
    if video:
        download.assert_called_once_with([COVER, *IMAGES])
    else:
        download.assert_not_called()


def test_import_requires_write_before_fetch(client, auth_headers, viewer_headers, offline):
    read_only = _key_headers(client, auth_headers, "materials.read")
    for endpoint, headers in [(WEB, viewer_headers), (OPEN, read_only)]:
        assert client.post(endpoint, json={"url": URL}).status_code == 401
        assert client.post(endpoint, headers=headers, json={"url": URL}).status_code == 403
    fetch, download = offline
    fetch.assert_not_called()
    download.assert_not_called()


def test_promote_existing_material(client, db, auth_headers):
    row = Material(platform="xhs", content_type="article", title="旧标题", url=URL,
                   starred=True, tags=["保留"], note="内部备注")
    db.add(row)
    db.commit()
    headers = _key_headers(client, auth_headers, "materials.write")
    result = client.post(OPEN, headers=headers, json={"url": URL + "?from=share"}).json()["data"]
    assert result["id"] == row.id
    assert "note" not in result and "starred" not in result
    detail = client.get(f"/api/v1/materials/{row.id}", headers=auth_headers).json()["data"]
    _assert_material(detail)
    assert detail["starred"] and detail["tags"] == ["保留"] and detail["note"] == "内部备注"


def test_import_deduplicates_note_across_endpoints(client, db, auth_headers, offline):
    headers = _key_headers(client, auth_headers, "materials.write")
    before = set(db.scalars(select(Material.id)))
    first = client.post(WEB, headers=auth_headers, json={"url": URL})
    assert first.status_code == 200
    material_id = first.json()["data"]["id"]
    repeat = client.post(OPEN, headers=headers, json={"url": URL + "?source=share"})
    assert repeat.status_code == 200
    assert repeat.json()["data"]["id"] == material_id
    assert all(call.call_count == 1 for call in offline)
    assert set(db.scalars(select(Material.id))) - before == {material_id}


def test_failed_commit_removes_downloads(db, offline, tmp_path, monkeypatch):
    monkeypatch.setattr(viral, "IMAGE_DIR", tmp_path)
    for url in LOCAL.values():
        (tmp_path / url.rsplit("/", 1)[1]).write_bytes(b"image")
    monkeypatch.setattr(db, "commit", Mock(side_effect=RuntimeError("commit failed")))
    with pytest.raises(RuntimeError, match="commit failed"):
        viral.import_note(db, URL)
    assert not list(tmp_path.iterdir())
    assert db.scalar(select(Material).where(Material.url == URL)) is None


@pytest.mark.parametrize("stage", ["fetch", "download"])
def test_failed_import_leaves_no_material(client, db, auth_headers, offline, stage):
    def unavailable(*args, **kwargs):
        fail("模拟上游服务失败", status=502)

    fetch, download = offline
    target = fetch if stage == "fetch" else download
    target.side_effect = unavailable
    before = set(db.scalars(select(Material.id)))
    response = client.post(WEB, headers=auth_headers, json={"url": URL})
    target.assert_called()
    assert response.status_code == 502
    assert response.json()["code"] != 0
    assert set(db.scalars(select(Material.id))) == before
    if stage == "fetch":
        download.assert_not_called()
