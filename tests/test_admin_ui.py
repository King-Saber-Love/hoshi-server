"""Admin console (HTML) tests for hoshi-server."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlencode

import pytest
import yaml
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    config_path = tmp_path / "hoshi.yml"
    db_path = tmp_path / "test.db"
    config_path.write_text(
        yaml.safe_dump(
            {
                "admin": {"username": "admin", "password": "admin-secret"},
                "server": {"host": "127.0.0.1", "port": 8787, "database": str(db_path)},
                "token": {"ttl_days": 7},
            }
        ),
        encoding="utf-8",
    )
    app = create_app(config_path=config_path, database_path=db_path)
    with TestClient(app) as test_client:
        yield test_client


def _login_admin(client: TestClient) -> None:
    resp = client.post(
        "/admin/login",
        content=urlencode({"username": "admin", "password": "admin-secret"}),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert resp.headers["location"] == "/admin/users"
    assert "hoshi_admin_session" in resp.cookies


def test_admin_login_required(client: TestClient):
    resp = client.get("/admin/users", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/login"


def test_admin_login_rejects_bad_password(client: TestClient):
    resp = client.post(
        "/admin/login",
        content=urlencode({"username": "admin", "password": "wrong"}),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 401
    assert "不正确" in resp.text


def test_admin_console_create_update_deactivate(client: TestClient):
    _login_admin(client)

    create = client.post(
        "/admin/users/new",
        content=urlencode(
            {
                "username": "alice",
                "password": "alice-pass",
                "model_base_url": "https://models.example/v1",
                "model_api_key": "model-key-alice",
            }
        ),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert create.status_code == 303, create.text
    assert "/admin/users" in create.headers["location"]

    listed = client.get("/admin/users")
    assert listed.status_code == 200
    assert "alice" in listed.text
    assert "https://models.example/v1" in listed.text

    updated = client.post(
        "/admin/users/alice/model-config",
        content=urlencode(
            {
                "model_base_url": "https://models.example/v2",
                "model_api_key": "model-key-alice-2",
            }
        ),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert updated.status_code == 303, updated.text

    # User API still works and sees the new model config.
    login = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "alice-pass"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["token"]
    cfg = client.get(
        "/api/v1/user/model-config",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert cfg.status_code == 200
    assert cfg.json() == {
        "base_url": "https://models.example/v2",
        "api_key": "model-key-alice-2",
    }

    deactivated = client.post(
        "/admin/users/alice/deactivate",
        content="",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert deactivated.status_code == 303, deactivated.text

    blocked = client.get(
        "/api/v1/user/model-config",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert blocked.status_code == 401

    again = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "alice-pass"},
    )
    assert again.status_code == 403
    assert again.json()["error"] == "account_invalid"


def test_admin_logout_clears_session(client: TestClient):
    _login_admin(client)
    out = client.post("/admin/logout", follow_redirects=False)
    assert out.status_code == 303
    assert out.headers["location"] == "/admin/login"
    again = client.get("/admin/users", follow_redirects=False)
    assert again.status_code == 303
    assert again.headers["location"] == "/admin/login"


def test_get_admin_users_query_auth_removed(client: TestClient):
    """Former GET /api/v1/admin/users?admin_password=... is no longer accepted."""
    resp = client.get(
        "/api/v1/admin/users",
        params={"admin_username": "admin", "admin_password": "admin-secret"},
    )
    assert resp.status_code == 405
