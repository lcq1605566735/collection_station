from conftest import ADMIN_EMAIL, DEFAULT_PASSWORD, VIEWER_EMAIL

USER_FIELDS = {"id", "name", "email", "role", "status", "lastLogin", "online"}
ROLE_FIELDS = {"role", "label", "desc", "perms"}
OPERATOR_EMAIL = "chen.yu@glint.studio"
EDITOR_EMAIL = "su.wan@glint.studio"


def _users(client, headers):
    response = client.get("/api/v1/users", headers=headers)
    assert response.status_code == 200
    return response.json()["data"]


def _roles(client, headers):
    response = client.get("/api/v1/roles", headers=headers)
    assert response.status_code == 200
    return response.json()["data"]


def _login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _user_by_email(client, headers, email):
    return next(user for user in _users(client, headers) if user["email"] == email)


def test_list_users_requires_token(client):
    response = client.get("/api/v1/users")
    assert response.status_code == 401


def test_list_users_forbidden_without_perm(client, viewer_headers):
    response = client.get("/api/v1/users", headers=viewer_headers)
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_list_users_returns_accounts(client, auth_headers):
    users = _users(client, auth_headers)
    assert len(users) == 4
    for user in users:
        assert set(user) == USER_FIELDS
        assert user["status"] == "active"
    by_role = {user["role"]: user for user in users}
    assert set(by_role) == {"admin", "operator", "editor", "viewer"}
    assert by_role["admin"]["email"] == ADMIN_EMAIL
    assert by_role["admin"]["online"] is True
    assert by_role["viewer"]["online"] is False
    assert by_role["viewer"]["lastLogin"] is not None


def test_production_seed_keeps_only_super_admin():
    from sqlalchemy import func, select

    from app.core.db import Base, SessionLocal, engine
    from app.models.role import Role
    from app.models.user import User
    from app.seed import run_seed

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        run_seed(session)
        users = session.scalars(select(User).order_by(User.id)).all()
        assert [user.email for user in users] == [ADMIN_EMAIL]
        assert [user.role for user in users] == ["admin"]
        assert session.scalar(select(func.count(Role.role))) == 4


def test_create_user(client, auth_headers):
    response = client.post(
        "/api/v1/users",
        json={
            "name": "周野",
            "email": "Zhou.Ye@glint.studio",
            "password": "Zhou@2026",
            "role": "operator",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == USER_FIELDS
    assert data["email"] == "zhou.ye@glint.studio"
    assert data["role"] == "operator"
    assert data["status"] == "active"
    assert data["online"] is False
    assert data["lastLogin"] is None
    assert len(_users(client, auth_headers)) == 5

    login = _login(client, "zhou.ye@glint.studio", "Zhou@2026")
    assert login.status_code == 200
    assert login.json()["data"]["role"] == "operator"


def test_create_user_requires_password(client, auth_headers):
    missing = client.post(
        "/api/v1/users",
        json={"name": "缺密码", "email": "no.pwd@glint.studio", "role": "editor"},
        headers=auth_headers,
    )
    assert missing.status_code == 422

    empty = client.post(
        "/api/v1/users",
        json={"name": "空密码", "email": "empty.pwd@glint.studio", "password": "", "role": "editor"},
        headers=auth_headers,
    )
    assert empty.status_code == 400
    assert empty.json()["code"] != 0


def test_create_user_rejects_admin_role(client, auth_headers):
    response = client.post(
        "/api/v1/users",
        json={
            "name": "新管理员",
            "email": "new.admin@glint.studio",
            "password": DEFAULT_PASSWORD,
            "role": "admin",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["code"] != 0


def test_create_user_rejects_unknown_role(client, auth_headers):
    response = client.post(
        "/api/v1/users",
        json={
            "name": "未知角色",
            "email": "unknown@glint.studio",
            "password": DEFAULT_PASSWORD,
            "role": "root",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_create_user_rejects_duplicate_email(client, auth_headers):
    response = client.post(
        "/api/v1/users",
        json={
            "name": "重复邮箱",
            "email": ADMIN_EMAIL.upper(),
            "password": DEFAULT_PASSWORD,
            "role": "editor",
        },
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] != 0


def test_create_user_requires_perm(client, viewer_headers):
    response = client.post(
        "/api/v1/users",
        json={
            "name": "无权限",
            "email": "noperm@glint.studio",
            "password": DEFAULT_PASSWORD,
            "role": "editor",
        },
        headers=viewer_headers,
    )
    assert response.status_code == 403


def test_update_user(client, auth_headers):
    editor = _user_by_email(client, auth_headers, EDITOR_EMAIL)

    response = client.put(
        f"/api/v1/users/{editor['id']}",
        json={
            "name": "苏晚晚",
            "email": "Su.Wan@glint.studio",
            "role": "viewer",
            "password": "NewPass@2026",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == USER_FIELDS
    assert data["name"] == "苏晚晚"
    assert data["email"] == EDITOR_EMAIL
    assert data["role"] == "viewer"

    assert _login(client, EDITOR_EMAIL, DEFAULT_PASSWORD).status_code == 401
    relogin = _login(client, EDITOR_EMAIL, "NewPass@2026")
    assert relogin.status_code == 200
    assert relogin.json()["data"]["perms"] == ["library.view", "batch.view"]

    # 密码留空表示不改
    unchanged = client.put(
        f"/api/v1/users/{editor['id']}",
        json={"name": "苏晚", "email": EDITOR_EMAIL, "role": "editor", "password": ""},
        headers=auth_headers,
    )
    assert unchanged.status_code == 200
    assert _login(client, EDITOR_EMAIL, "NewPass@2026").status_code == 200


def test_update_user_rejects_admin_role(client, auth_headers):
    editor = _user_by_email(client, auth_headers, EDITOR_EMAIL)
    response = client.put(
        f"/api/v1/users/{editor['id']}",
        json={"name": "苏晚", "email": EDITOR_EMAIL, "role": "admin"},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["code"] != 0


def test_update_user_blocks_admin_role_change(client, auth_headers):
    admin = _user_by_email(client, auth_headers, ADMIN_EMAIL)
    response = client.put(
        f"/api/v1/users/{admin['id']}",
        json={"name": "林墨", "email": ADMIN_EMAIL, "role": "viewer"},
        headers=auth_headers,
    )
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_update_user_allows_admin_profile_change(client, auth_headers):
    admin = _user_by_email(client, auth_headers, ADMIN_EMAIL)
    response = client.put(
        f"/api/v1/users/{admin['id']}",
        json={
            "name": "林墨",
            "email": "Lin.Mo@glint.studio",
            "role": "admin",
            "password": "Admin@2026",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["role"] == "admin"
    assert data["email"] == ADMIN_EMAIL
    assert _login(client, ADMIN_EMAIL, "Admin@2026").status_code == 200


def test_update_user_rejects_duplicate_email(client, auth_headers):
    editor = _user_by_email(client, auth_headers, EDITOR_EMAIL)
    response = client.put(
        f"/api/v1/users/{editor['id']}",
        json={"name": "苏晚", "email": ADMIN_EMAIL.upper(), "role": "editor"},
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] != 0


def test_update_user_missing(client, auth_headers):
    response = client.put(
        "/api/v1/users/99999",
        json={"name": "不存在", "email": "ghost@glint.studio", "role": "editor"},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_update_user_requires_perm(client, viewer_headers):
    response = client.put(
        "/api/v1/users/1",
        json={"name": "无权限", "email": "noperm@glint.studio", "role": "editor"},
        headers=viewer_headers,
    )
    assert response.status_code == 403


def test_delete_user(client, auth_headers):
    operator = _user_by_email(client, auth_headers, OPERATOR_EMAIL)

    response = client.delete(f"/api/v1/users/{operator['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"] == {"id": operator["id"]}

    remaining = _users(client, auth_headers)
    assert len(remaining) == 3
    assert all(user["email"] != OPERATOR_EMAIL for user in remaining)
    assert _login(client, OPERATOR_EMAIL, DEFAULT_PASSWORD).status_code == 401


def test_delete_user_blocks_self(client, auth_headers):
    admin = _user_by_email(client, auth_headers, ADMIN_EMAIL)
    response = client.delete(f"/api/v1/users/{admin['id']}", headers=auth_headers)
    assert response.status_code == 403
    assert response.json()["code"] != 0
    assert len(_users(client, auth_headers)) == 4


def test_delete_user_missing(client, auth_headers):
    response = client.delete("/api/v1/users/99999", headers=auth_headers)
    assert response.status_code == 404


def test_delete_user_requires_perm(client, viewer_headers):
    response = client.delete("/api/v1/users/1", headers=viewer_headers)
    assert response.status_code == 403


def test_delete_last_admin_is_blocked(client, auth_headers):
    granted = client.put(
        "/api/v1/roles/operator/perms",
        json={
            "perms": [
                "library.view",
                "collect.view",
                "collect.run",
                "batch.view",
                "tools.manage",
                "users.manage",
            ]
        },
        headers=auth_headers,
    )
    assert granted.status_code == 200

    login = _login(client, OPERATOR_EMAIL, DEFAULT_PASSWORD)
    assert login.status_code == 200
    operator_headers = {"Authorization": f"Bearer {login.json()['data']['token']}"}

    admin = _user_by_email(client, operator_headers, ADMIN_EMAIL)
    blocked = client.delete(f"/api/v1/users/{admin['id']}", headers=operator_headers)
    assert blocked.status_code == 403
    assert blocked.json()["code"] != 0
    assert len(_users(client, auth_headers)) == 4


def test_update_user_role(client, auth_headers):
    users = _users(client, auth_headers)
    editor = next(user for user in users if user["role"] == "editor")

    response = client.patch(
        f"/api/v1/users/{editor['id']}/role",
        json={"role": "viewer"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["role"] == "viewer"

    unknown = client.patch(
        f"/api/v1/users/{editor['id']}/role",
        json={"role": "root"},
        headers=auth_headers,
    )
    assert unknown.status_code == 400

    missing = client.patch(
        "/api/v1/users/99999/role",
        json={"role": "viewer"},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_update_user_status_blocks_disabled_token(client, auth_headers, viewer_headers):
    users = _users(client, auth_headers)
    viewer = next(user for user in users if user["email"] == VIEWER_EMAIL)

    response = client.patch(
        f"/api/v1/users/{viewer['id']}/status",
        json={"status": "disabled"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "disabled"

    me = client.get("/api/v1/auth/me", headers=viewer_headers)
    assert me.status_code == 403

    invalid = client.patch(
        f"/api/v1/users/{viewer['id']}/status",
        json={"status": "paused"},
        headers=auth_headers,
    )
    assert invalid.status_code == 400


def test_cannot_change_own_role_or_status(client, auth_headers):
    users = _users(client, auth_headers)
    admin = next(user for user in users if user["email"] == ADMIN_EMAIL)

    role_response = client.patch(
        f"/api/v1/users/{admin['id']}/role",
        json={"role": "viewer"},
        headers=auth_headers,
    )
    assert role_response.status_code == 403

    status_response = client.patch(
        f"/api/v1/users/{admin['id']}/status",
        json={"status": "disabled"},
        headers=auth_headers,
    )
    assert status_response.status_code == 403


def test_list_roles(client, auth_headers):
    roles = _roles(client, auth_headers)
    assert [role["role"] for role in roles] == ["admin", "operator", "editor", "viewer"]
    for role in roles:
        assert set(role) == ROLE_FIELDS
        assert role["label"]
        assert role["desc"]
    admin = roles[0]
    assert len(admin["perms"]) == 7
    viewer = roles[-1]
    assert viewer["perms"] == ["library.view", "batch.view"]


def test_list_roles_requires_perm(client, viewer_headers):
    response = client.get("/api/v1/roles", headers=viewer_headers)
    assert response.status_code == 403


def test_update_role_perms(client, auth_headers):
    response = client.put(
        "/api/v1/roles/editor/perms",
        json={"perms": ["library.view", "library.write", "collect.view"]},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == ROLE_FIELDS
    assert data["perms"] == ["library.view", "library.write", "collect.view"]

    editor = next(role for role in _roles(client, auth_headers) if role["role"] == "editor")
    assert editor["perms"] == ["library.view", "library.write", "collect.view"]

    login = _login(client, EDITOR_EMAIL, DEFAULT_PASSWORD)
    assert login.status_code == 200
    assert login.json()["data"]["perms"] == ["library.view", "library.write", "collect.view"]


def test_admin_role_perms_are_read_only(client, auth_headers):
    response = client.put(
        "/api/v1/roles/admin/perms",
        json={"perms": ["library.view"]},
        headers=auth_headers,
    )
    assert response.status_code == 403
    assert response.json()["code"] != 0
    admin = next(role for role in _roles(client, auth_headers) if role["role"] == "admin")
    assert len(admin["perms"]) == 7


def test_update_role_perms_rejects_unknown_perm(client, auth_headers):
    response = client.put(
        "/api/v1/roles/viewer/perms",
        json={"perms": ["library.view", "library.delete"]},
        headers=auth_headers,
    )
    assert response.status_code == 400

    missing = client.put(
        "/api/v1/roles/root/perms",
        json={"perms": ["library.view"]},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_update_role_perms_requires_perm(client, viewer_headers):
    response = client.put(
        "/api/v1/roles/editor/perms",
        json={"perms": ["library.view"]},
        headers=viewer_headers,
    )
    assert response.status_code == 403
