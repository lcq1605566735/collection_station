from conftest import ADMIN_EMAIL, DEFAULT_PASSWORD, VIEWER_EMAIL

ALL_PERMS = {
    "library.view",
    "library.write",
    "collect.view",
    "collect.run",
    "batch.view",
    "tools.manage",
    "users.manage",
}


def test_login_returns_token_and_user(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    data = body["data"]
    assert set(data) == {"token", "id", "name", "email", "role", "perms"}
    assert data["token"]
    assert data["name"] == "林墨"
    assert data["email"] == ADMIN_EMAIL
    assert data["role"] == "admin"
    assert set(data["perms"]) == ALL_PERMS


def test_login_ignores_email_case(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL.upper(), "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 200
    assert response.json()["data"]["email"] == ADMIN_EMAIL


def test_login_rejects_wrong_password(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": "wrong-password"},
    )
    assert response.status_code == 401
    body = response.json()
    assert body["code"] != 0
    assert body["message"]
    assert body["data"] is None


def test_login_rejects_unknown_email(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@glint.studio", "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 401
    assert response.json()["code"] != 0


def test_login_rejects_disabled_account(client, auth_headers):
    users = client.get("/api/v1/users", headers=auth_headers).json()["data"]
    viewer = next(user for user in users if user["email"] == VIEWER_EMAIL)
    disabled = client.patch(
        f"/api/v1/users/{viewer['id']}/status",
        json={"status": "disabled"},
        headers=auth_headers,
    )
    assert disabled.status_code == 200

    response = client.post(
        "/api/v1/auth/login",
        json={"email": VIEWER_EMAIL, "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_me_requires_token(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["code"] != 0


def test_me_rejects_bad_token(client):
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-token"}
    )
    assert response.status_code == 401


def test_me_returns_current_user(client, auth_headers):
    response = client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == {"id", "name", "email", "role", "perms"}
    assert data["email"] == ADMIN_EMAIL
    assert data["role"] == "admin"
    assert set(data["perms"]) == ALL_PERMS


def test_logout_succeeds_with_token(client, auth_headers):
    response = client.post("/api/v1/auth/logout", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["code"] == 0


def test_logout_requires_token(client):
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 401
