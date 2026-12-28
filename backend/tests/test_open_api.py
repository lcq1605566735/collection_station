from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.db import SessionLocal, utcnow
from app.core.security import hash_api_key
from app.models.api_key import ApiKey
from app.models.material import Material
from app.routers import open_api
from demo_data import ACTIVE_KEY, REVOKED_KEY

TAG = "开放接口测试标签"
MATERIAL_FIELDS = {
    "id",
    "platform",
    "type",
    "cover",
    "title",
    "author",
    "tags",
    "content",
    "url",
    "note",
    "batch",
    "stats",
    "collectedAt",
    "starred",
}
RATE_LIMIT_FIELDS = {"limit", "reset", "remaining"}


@pytest.fixture(autouse=True)
def _reset_rate_windows():
    open_api._WINDOWS.clear()
    yield
    open_api._WINDOWS.clear()


def _headers(plain_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {plain_key}"}


def _add_materials(db) -> list[int]:
    now = utcnow()
    rows = [
        Material(
            platform="xhs",
            content_type="article",
            cover=1,
            title="医美真实体验分享",
            author="小红薯",
            tags=[TAG, "医美"],
            content="正文 A",
            url="https://example.com/a",
            note=None,
            batch="b1",
            stats_likes=10,
            stats_comments=2,
            stats_shares=1,
            collected_at=now - timedelta(days=2),
            starred=False,
        ),
        Material(
            platform="xhs",
            content_type="comment",
            cover=2,
            title="评论二",
            author="路人",
            tags=[TAG],
            content="正文 B",
            url=None,
            note="备注",
            batch="b1",
            stats_likes=1,
            stats_comments=0,
            stats_shares=0,
            collected_at=now - timedelta(days=1),
            starred=True,
        ),
        Material(
            platform="douyin",
            content_type="article",
            cover=3,
            title="抖音测评",
            author="阿抖",
            tags=[TAG],
            content="正文 C",
            url=None,
            note=None,
            batch=None,
            stats_likes=5,
            stats_comments=1,
            stats_shares=0,
            collected_at=now,
            starred=False,
        ),
    ]
    db.add_all(rows)
    db.commit()
    return [row.id for row in rows]


def _key_row(plain_key: str) -> ApiKey:
    with SessionLocal() as session:
        return session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(plain_key)))


def _update_key(plain_key: str, **fields) -> None:
    with SessionLocal() as session:
        record = session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(plain_key)))
        for name, value in fields.items():
            setattr(record, name, value)
        session.commit()


def _create_key(client, auth_headers, scope: list[str]) -> str:
    response = client.post(
        "/api/v1/api-keys", json={"name": "对外测试 Key", "scope": scope}, headers=auth_headers
    )
    assert response.status_code == 200
    return response.json()["data"]["key"]


def test_open_materials_requires_api_key(client):
    missing = client.get("/open/v1/materials")
    assert missing.status_code == 401
    assert missing.json()["code"] != 0

    unknown = client.get("/open/v1/materials", headers=_headers("glint_live_not_a_real_key"))
    assert unknown.status_code == 401


def test_open_materials_rejects_revoked_key(client):
    response = client.get("/open/v1/materials", headers=_headers(REVOKED_KEY))
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_open_materials_requires_read_scope(client, auth_headers):
    plain = _create_key(client, auth_headers, ["materials.count"])
    response = client.get("/open/v1/materials", headers=_headers(plain))
    assert response.status_code == 403

    row = _key_row(plain)
    assert row.requests == 1
    assert row.errors == 1
    assert row.quota_used == 0
    assert row.last_used is not None

    allowed = client.get("/open/v1/materials/count", headers=_headers(plain))
    assert allowed.status_code == 200


def test_open_materials_count_requires_count_scope(client, auth_headers):
    plain = _create_key(client, auth_headers, ["materials.read"])
    response = client.get("/open/v1/materials/count", headers=_headers(plain))
    assert response.status_code == 403
    assert _key_row(plain).errors == 1


def test_open_materials_envelope_and_filters(client, db):
    _add_materials(db)
    response = client.get(
        "/open/v1/materials",
        params={"tag": TAG, "page": 1, "size": 2},
        headers=_headers(ACTIVE_KEY),
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"code", "data", "rate_limit"}
    assert body["code"] == 0
    assert set(body["data"]) == {"items", "total", "page", "size"}
    assert body["data"]["total"] == 3
    assert body["data"]["page"] == 1
    assert body["data"]["size"] == 2
    assert len(body["data"]["items"]) == 2
    assert set(body["rate_limit"]) == RATE_LIMIT_FIELDS
    assert body["rate_limit"]["limit"] == 60
    assert body["rate_limit"]["remaining"] == 59
    assert body["rate_limit"]["reset"] > 0

    newest = body["data"]["items"][0]
    assert set(newest) == MATERIAL_FIELDS
    assert newest["platform"] == "douyin"
    assert newest["type"] == "article"
    assert newest["tags"] == [TAG]
    assert newest["stats"] == {"likes": 5, "comments": 1, "shares": 0}
    assert newest["starred"] is False

    by_platform = client.get(
        "/open/v1/materials",
        params={"tag": TAG, "platform": "xhs"},
        headers=_headers(ACTIVE_KEY),
    ).json()["data"]
    assert by_platform["total"] == 2

    by_keyword = client.get(
        "/open/v1/materials",
        params={"tag": TAG, "keyword": "抖音测评"},
        headers=_headers(ACTIVE_KEY),
    ).json()["data"]
    assert by_keyword["total"] == 1
    assert by_keyword["items"][0]["title"] == "抖音测评"

    second_page = client.get(
        "/open/v1/materials",
        params={"tag": TAG, "page": 2, "size": 2},
        headers=_headers(ACTIVE_KEY),
    ).json()["data"]
    assert second_page["total"] == 3
    assert second_page["page"] == 2
    assert len(second_page["items"]) == 1


def test_open_material_detail_and_not_found(client, db):
    ids = _add_materials(db)
    response = client.get(f"/open/v1/materials/{ids[0]}", headers=_headers(ACTIVE_KEY))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"code", "data", "rate_limit"}
    assert body["data"]["total"] == 1
    assert body["data"]["page"] == 1
    assert body["data"]["size"] == 1
    assert body["data"]["items"][0]["id"] == ids[0]
    assert set(body["data"]["items"][0]) == MATERIAL_FIELDS
    assert set(body["rate_limit"]) == RATE_LIMIT_FIELDS

    missing = client.get("/open/v1/materials/999999", headers=_headers(ACTIVE_KEY))
    assert missing.status_code == 404
    assert missing.json()["code"] != 0


def test_open_materials_count_groups_by_platform(client, db):
    _add_materials(db)
    response = client.get(
        "/open/v1/materials/count", params={"tag": TAG}, headers=_headers(ACTIVE_KEY)
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"code", "data", "rate_limit"}
    assert body["data"]["items"] == [
        {"platform": "xhs", "count": 2},
        {"platform": "douyin", "count": 1},
    ]
    assert body["data"]["total"] == 3
    assert body["data"]["page"] == 1
    assert body["data"]["size"] == 2

    recent = client.get(
        "/open/v1/materials/count",
        params={"tag": TAG, "start": (utcnow() - timedelta(hours=1)).isoformat()},
        headers=_headers(ACTIVE_KEY),
    ).json()["data"]
    assert recent["total"] == 1
    assert recent["items"] == [{"platform": "douyin", "count": 1}]

    older = client.get(
        "/open/v1/materials/count",
        params={"tag": TAG, "end": (utcnow() - timedelta(hours=1)).isoformat()},
        headers=_headers(ACTIVE_KEY),
    ).json()["data"]
    assert older["total"] == 2

    bad_time = client.get(
        "/open/v1/materials/count",
        params={"tag": TAG, "start": "not-a-date"},
        headers=_headers(ACTIVE_KEY),
    )
    assert bad_time.status_code == 400


def test_open_calls_accumulate_counters(client, db, auth_headers):
    ids = _add_materials(db)
    before = _key_row(ACTIVE_KEY)

    assert client.get("/open/v1/materials", headers=_headers(ACTIVE_KEY)).status_code == 200
    assert (
        client.get(f"/open/v1/materials/{ids[0]}", headers=_headers(ACTIVE_KEY)).status_code
        == 200
    )
    assert client.get("/open/v1/materials/999999", headers=_headers(ACTIVE_KEY)).status_code == 404

    after = _key_row(ACTIVE_KEY)
    assert after.requests == before.requests + 3
    assert after.errors == before.errors + 1
    assert after.quota_used == before.quota_used + 2
    assert after.last_used is not None
    assert after.last_used > before.last_used

    listed = client.get("/api/v1/api-keys", headers=auth_headers).json()["data"]
    active = next(item for item in listed if item["status"] == "active")
    assert active["requests"] == before.requests + 3
    assert active["errors"] == before.errors + 1
    assert active["quota"] == {"total": before.quota_total, "used": before.quota_used + 2}
    assert active["lastUsed"] is not None


def test_open_rate_limit_exceeded_returns_429(client):
    before = _key_row(ACTIVE_KEY)
    _update_key(ACTIVE_KEY, rate_limit=1)

    first = client.get("/open/v1/materials", headers=_headers(ACTIVE_KEY))
    assert first.status_code == 200
    assert first.json()["rate_limit"] == {
        "limit": 1,
        "reset": first.json()["rate_limit"]["reset"],
        "remaining": 0,
    }

    second = client.get("/open/v1/materials", headers=_headers(ACTIVE_KEY))
    assert second.status_code == 429
    assert second.json()["code"] != 0

    after = _key_row(ACTIVE_KEY)
    assert after.requests == before.requests + 2
    assert after.errors == before.errors + 1
    assert after.quota_used == before.quota_used + 1


def test_open_quota_exhausted_returns_429(client):
    before = _key_row(ACTIVE_KEY)
    _update_key(ACTIVE_KEY, quota_total=before.quota_used)

    response = client.get("/open/v1/materials", headers=_headers(ACTIVE_KEY))
    assert response.status_code == 429
    assert response.json()["code"] != 0

    after = _key_row(ACTIVE_KEY)
    assert after.requests == before.requests + 1
    assert after.errors == before.errors + 1
    assert after.quota_used == before.quota_used

    # quota_total 为 0 表示不限额
    _update_key(ACTIVE_KEY, quota_total=0)
    assert client.get("/open/v1/materials", headers=_headers(ACTIVE_KEY)).status_code == 200


def test_rotated_key_invalidates_old_secret(client, auth_headers):
    keys = client.get("/api/v1/api-keys", headers=auth_headers).json()["data"]
    active = next(item for item in keys if item["status"] == "active")
    rotated = client.post(
        f"/api/v1/api-keys/{active['id']}/rotate", headers=auth_headers
    ).json()["data"]
    new_plain = rotated["key"]

    assert client.get("/open/v1/materials", headers=_headers(ACTIVE_KEY)).status_code == 401
    assert client.get("/open/v1/materials", headers=_headers(new_plain)).status_code == 200
