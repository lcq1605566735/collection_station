from collections import Counter

from sqlalchemy import select

from app.core.deps import PERM_DEFS
from app.models.material import Material
from app.models.tag import Tag

REQUIRED_CHANNELS = {
    "douyin",
    "xhs",
    "bili",
    "weibo",
    "wx",
    "toutiao",
    "zhihu",
    "baidu",
    "google",
}
RESERVED_CHANNELS = {"baidu", "google"}
PLATFORM_FIELDS = {"id", "name", "short", "color", "tint", "kinds", "status"}


def _get(client, headers, path):
    response = client.get(path, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    return body["data"]


def test_meta_requires_login(client):
    assert client.get("/api/v1/meta/platforms").status_code == 401
    assert client.get("/api/v1/meta/tags").status_code == 401
    assert client.get("/api/v1/meta/permissions").status_code == 401


def test_platforms_contain_required_channels_with_status(client, auth_headers):
    platforms = _get(client, auth_headers, "/api/v1/meta/platforms")
    by_id = {record["id"]: record for record in platforms}
    assert REQUIRED_CHANNELS == set(by_id)
    assert len(platforms) == 9
    # @doc REQ-007：youtube、ins 已从渠道字典移除
    assert not {"youtube", "ins", "xigua"} & set(by_id)

    for record in platforms:
        assert set(record) == PLATFORM_FIELDS
        assert record["status"] in ("active", "reserved")
        assert record["name"] and record["short"] and record["color"] and record["tint"]

    for channel in REQUIRED_CHANNELS:
        expected = "reserved" if channel in RESERVED_CHANNELS else "active"
        assert by_id[channel]["status"] == expected
    assert by_id["wx"]["kinds"] == ["文章"]
    assert by_id["douyin"]["kinds"] == ["文章", "评论"]


def test_tags_counts_match_materials(client, auth_headers, db):
    expected = Counter()
    for material in db.scalars(select(Material)).all():
        for name in material.tags or []:
            expected[name] += 1
    dictionary = {record.name for record in db.scalars(select(Tag)).all()}

    tags = _get(client, auth_headers, "/api/v1/meta/tags")
    for record in tags:
        assert set(record) == {"name", "count"}
    counts = {record["name"]: record["count"] for record in tags}
    assert len(counts) == len(tags)
    assert set(expected) <= set(counts)
    assert dictionary <= set(counts)
    for name, count in counts.items():
        assert count == expected.get(name, 0)
    assert sum(counts.values()) == sum(expected.values())


def test_tag_count_follows_materials(client, auth_headers):
    before = {
        record["name"]: record["count"]
        for record in _get(client, auth_headers, "/api/v1/meta/tags")
    }
    created = client.post(
        "/api/v1/materials",
        json={
            "platform": "xhs",
            "type": "article",
            "title": "标签计数用素材",
            "tags": ["种草"],
        },
        headers=auth_headers,
    )
    assert created.status_code == 200

    after = {
        record["name"]: record["count"]
        for record in _get(client, auth_headers, "/api/v1/meta/tags")
    }
    assert after["种草"] == before.get("种草", 0) + 1


def test_meta_readable_by_any_login(client, viewer_headers):
    assert _get(client, viewer_headers, "/api/v1/meta/platforms")
    assert _get(client, viewer_headers, "/api/v1/meta/tags")


def test_permissions_use_perm_defs(client, auth_headers, viewer_headers):
    permissions = _get(client, auth_headers, "/api/v1/meta/permissions")
    assert permissions == PERM_DEFS
    assert len(permissions) == 7
    for record in permissions:
        assert set(record) == {"key", "label", "hint"}

    denied = client.get("/api/v1/meta/permissions", headers=viewer_headers)
    assert denied.status_code == 403
    assert denied.json()["code"] != 0
