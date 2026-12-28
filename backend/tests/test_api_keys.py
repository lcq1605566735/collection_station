from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.security import api_key_prefix, hash_api_key
from app.models.api_key import ApiKey
from demo_data import ACTIVE_KEY, REVOKED_KEY

KEY_FIELDS = {
    "id",
    "name",
    "key",
    "owner",
    "createdAt",
    "lastUsed",
    "status",
    "rateLimit",
    "scope",
    "requests",
    "errors",
    "quota",
}
ENDPOINT_FIELDS = {"method", "path", "desc", "params", "scope"}


def _keys(client, headers):
    response = client.get("/api/v1/api-keys", headers=headers)
    assert response.status_code == 200
    return response.json()["data"]


def _stored_values() -> set[str]:
    with SessionLocal() as session:
        rows = session.scalars(select(ApiKey)).all()
        return {
            value
            for row in rows
            for value in (row.name, row.key_prefix, row.key_hash, row.owner or "")
        }


def test_list_api_keys_returns_masked_seeded_keys(client, auth_headers):
    keys = _keys(client, auth_headers)
    assert len(keys) == 2
    for key in keys:
        assert set(key) == KEY_FIELDS
        assert key["key"].endswith("••••")
        assert ACTIVE_KEY not in key["key"]
        assert REVOKED_KEY not in key["key"]

    active, revoked = keys
    assert active["status"] == "active"
    assert active["name"] == "产品团队 · 周野的 BI 报表"
    assert active["owner"] == "周野"
    assert active["scope"] == ["materials.read", "materials.count"]
    assert active["rateLimit"] == "60/分钟"
    assert active["quota"] == {"total": 18000, "used": 6240}
    assert active["requests"] == 3412
    assert active["errors"] == 7
    assert active["createdAt"].startswith("2026-11-18")
    assert active["lastUsed"].startswith("2026-12-09T10:32")

    assert revoked["status"] == "revoked"
    assert revoked["rateLimit"] == "30/分钟"
    assert revoked["scope"] == ["materials.read"]


def test_api_keys_require_tools_manage(client, viewer_headers):
    assert client.get("/api/v1/api-keys").status_code == 401
    assert client.get("/api/v1/api-keys", headers=viewer_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/api-keys", json={"name": "无权限"}, headers=viewer_headers
        ).status_code
        == 403
    )
    assert client.get("/api/v1/open-api/endpoints", headers=viewer_headers).status_code == 403


def test_create_key_returns_plaintext_once_and_stores_only_hash(client, auth_headers):
    response = client.post(
        "/api/v1/api-keys",
        json={
            "name": "  数据团队 · 看板  ",
            "owner": "周野",
            "rateLimit": "30/分钟",
            "quotaTotal": 100,
            "scope": ["materials.read", "materials.read", "materials.count"],
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    plain = data["key"]
    assert set(data) == KEY_FIELDS
    assert plain.startswith("glint_live_")
    assert len(plain) > len(api_key_prefix(plain))
    assert data["name"] == "数据团队 · 看板"
    assert data["owner"] == "周野"
    assert data["status"] == "active"
    assert data["rateLimit"] == "30/分钟"
    assert data["scope"] == ["materials.read", "materials.count"]
    assert data["quota"] == {"total": 100, "used": 0}
    assert data["requests"] == 0
    assert data["errors"] == 0
    assert data["lastUsed"] is None

    listed = next(item for item in _keys(client, auth_headers) if item["id"] == data["id"])
    assert listed["key"] == f"{api_key_prefix(plain)}••••"
    assert plain not in listed["key"]

    assert plain not in _stored_values()
    with SessionLocal() as session:
        record = session.get(ApiKey, data["id"])
        assert record.key_hash == hash_api_key(plain)
        assert record.key_prefix == api_key_prefix(plain)
        assert record.rate_limit == 30
        assert record.quota_total == 100
        assert record.quota_used == 0


def test_create_key_defaults_and_integer_rate_limit(client, auth_headers):
    response = client.post(
        "/api/v1/api-keys", json={"name": "默认 Key", "rateLimit": 120}, headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["rateLimit"] == "120/分钟"
    assert data["quota"] == {"total": 18000, "used": 0}
    assert data["scope"] == []
    assert data["owner"] is None


def test_create_key_rejects_blank_name_and_unknown_scope(client, auth_headers):
    blank = client.post("/api/v1/api-keys", json={"name": "   "}, headers=auth_headers)
    assert blank.status_code == 400
    assert blank.json()["code"] != 0

    unknown = client.post(
        "/api/v1/api-keys",
        json={"name": "未知 scope", "scope": ["materials.delete"]},
        headers=auth_headers,
    )
    assert unknown.status_code == 400
    assert len(_keys(client, auth_headers)) == 2


def test_rotate_key_returns_new_plaintext_and_invalidates_old(client, auth_headers):
    target = _keys(client, auth_headers)[0]
    response = client.post(f"/api/v1/api-keys/{target['id']}/rotate", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    new_plain = data["key"]
    assert set(data) == KEY_FIELDS
    assert new_plain.startswith("glint_live_")
    assert new_plain != ACTIVE_KEY
    assert data["id"] == target["id"]
    assert data["status"] == "active"
    assert data["scope"] == target["scope"]
    assert data["quota"] == target["quota"]

    listed = next(item for item in _keys(client, auth_headers) if item["id"] == target["id"])
    assert listed["key"] == f"{api_key_prefix(new_plain)}••••"
    assert new_plain not in _stored_values()

    with SessionLocal() as session:
        assert (
            session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(ACTIVE_KEY)))
            is None
        )
        assert (
            session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(new_plain)))
            is not None
        )


def test_rotate_unknown_key_returns_404(client, auth_headers):
    response = client.post("/api/v1/api-keys/99999/rotate", headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["code"] != 0


def test_list_open_endpoints(client, auth_headers):
    response = client.get("/api/v1/open-api/endpoints", headers=auth_headers)
    assert response.status_code == 200
    endpoints = response.json()["data"]
    assert [item["path"] for item in endpoints] == [
        "/api/v1/materials",
        "/api/v1/materials/{id}",
        "/api/v1/materials/count",
        "/open/v1/viral/import",
    ]
    assert set(endpoints[3]) == ENDPOINT_FIELDS
    assert endpoints[3]["method"] == "POST"
    assert endpoints[3]["scope"] == "materials.write"
    for item in endpoints[:3]:
        assert set(item) == ENDPOINT_FIELDS
        assert item["method"] == "GET"
        assert item["desc"]
        assert item["scope"] in {"materials.read", "materials.count"}
    assert endpoints[0]["params"] == "keyword, platform, tag, page, size"
    assert endpoints[1]["params"] == "-"
    assert endpoints[2]["params"] == "platform, tag, start, end"
