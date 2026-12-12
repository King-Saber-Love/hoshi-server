"""API tests for hoshi-server: login, logout, model-config, deactivate."""
from __future__ import annotations

import time
from pathlib import Path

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


ADMIN = {"admin_username": "admin", "admin_password": "admin-secret"}


def _create_user(client: TestClient, username: str = "alice", password: str = "alice-pass"):
    resp = client.post(
        "/api/v1/admin/users",
        json={
            **ADMIN,
            "username": username,
            "password": password,
            "model_base_url": "https://models.example/v1",
            "model_api_key": "model-key-alice",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_healthz(client: TestClient):
    assert client.get("/healthz").json() == {"ok": True}


def test_login_success_and_model_config(client: TestClient):
    _create_user(client)
    login = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "alice-pass"},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    assert "token" in body
    assert body["username"] == "alice"
    assert body["expires_at"] > time.time()

    cfg = client.get(
        "/api/v1/user/model-config",
        headers={"Authorization": f"Bearer {body['token']}"},
    )
    assert cfg.status_code == 200
    assert cfg.json() == {
        "base_url": "https://models.example/v1",
        "api_key": "model-key-alice",
    }


def test_login_failed_vs_account_invalid(client: TestClient):
    _create_user(client)
    bad = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "wrong"},
    )
    assert bad.status_code == 401
    assert bad.json()["error"] == "login_failed"

    missing = client.post(
        "/api/v1/user/login",
        json={"username": "nobody", "password": "x"},
    )
    assert missing.status_code == 403
    assert missing.json()["error"] == "account_invalid"


def test_logout_revokes_token(client: TestClient):
    _create_user(client)
    token = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "alice-pass"},
    ).json()["token"]

    out = client.post(
        "/api/v1/user/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert out.status_code == 200
    assert out.json()["ok"] is True

    cfg = client.get(
        "/api/v1/user/model-config",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert cfg.status_code == 401
    assert cfg.json()["error"] == "unauthorized"


def test_deactivate_revokes_tokens_and_blocks_login(client: TestClient):
    _create_user(client)
    token = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "alice-pass"},
    ).json()["token"]

    deactivated = client.post(
        "/api/v1/admin/users/alice/deactivate",
        json=ADMIN,
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["active"] is False

    cfg = client.get(
        "/api/v1/user/model-config",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert cfg.status_code == 401

    again = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "alice-pass"},
    )
    assert again.status_code == 403
    assert again.json()["error"] == "account_invalid"


def test_admin_update_model_config(client: TestClient):
    _create_user(client)
    updated = client.patch(
        "/api/v1/admin/users/alice/model-config",
        json={
            **ADMIN,
            "model_base_url": "https://models.example/v2",
            "model_api_key": "new-key",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["model_base_url"] == "https://models.example/v2"

    token = client.post(
        "/api/v1/user/login",
        json={"username": "alice", "password": "alice-pass"},
    ).json()["token"]
    cfg = client.get(
        "/api/v1/user/model-config",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert cfg["base_url"] == "https://models.example/v2"
    assert cfg["api_key"] == "new-key"


def test_admin_auth_required(client: TestClient):
    resp = client.post(
        "/api/v1/admin/users",
        json={
            "admin_username": "admin",
            "admin_password": "wrong",
            "username": "bob",
            "password": "x",
            "model_base_url": "https://x",
            "model_api_key": "k",
        },
    )
    assert resp.status_code == 401
    assert resp.json()["error"] == "admin_unauthorized"
