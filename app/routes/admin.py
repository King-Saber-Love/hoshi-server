"""Admin user and model-config management JSON routes."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..auth import AuthError, hash_password, verify_admin
from ..schemas import (
    CreateUserRequest,
    DeactivateUserRequest,
    GetUserRequest,
    ListUsersRequest,
    UpdateModelConfigRequest,
    UserPublic,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def _public(user) -> UserPublic:
    return UserPublic(
        username=user.username,
        active=user.active,
        model_base_url=user.model_base_url,
        has_model_api_key=bool(user.model_api_key),
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def _admin_guard(cfg, username: str, password: str):
    try:
        verify_admin(cfg, username, password)
    except AuthError as exc:
        return JSONResponse(
            status_code=401,
            content={"error": exc.code, "message": exc.message},
        )
    return None


@router.post("/users")
def create_user(body: CreateUserRequest, request: Request):
    cfg = request.app.state.cfg
    denied = _admin_guard(cfg, body.admin_username, body.admin_password)
    if denied is not None:
        return denied
    db = request.app.state.db
    if db.get_user_by_username(body.username) is not None:
        return JSONResponse(
            status_code=409,
            content={"error": "user_exists", "message": "Username already exists"},
        )
    password_hash, password_salt = hash_password(body.password)
    try:
        user = db.create_user(
            username=body.username,
            password_hash=password_hash,
            password_salt=password_salt,
            model_base_url=body.model_base_url,
            model_api_key=body.model_api_key,
        )
    except sqlite3.IntegrityError:
        return JSONResponse(
            status_code=409,
            content={"error": "user_exists", "message": "Username already exists"},
        )
    return _public(user)


@router.post("/users/list")
def list_users_post(body: ListUsersRequest, request: Request):
    cfg = request.app.state.cfg
    denied = _admin_guard(cfg, body.admin_username, body.admin_password)
    if denied is not None:
        return denied
    users = request.app.state.db.list_users()
    return [_public(u) for u in users]


@router.post("/users/{username}/get")
def get_user(username: str, body: GetUserRequest, request: Request):
    cfg = request.app.state.cfg
    denied = _admin_guard(cfg, body.admin_username, body.admin_password)
    if denied is not None:
        return denied
    user = request.app.state.db.get_user_by_username(username)
    if user is None:
        return JSONResponse(
            status_code=404,
            content={"error": "user_not_found", "message": "User not found"},
        )
    return _public(user)


@router.patch("/users/{username}/model-config")
def update_model_config(username: str, body: UpdateModelConfigRequest, request: Request):
    cfg = request.app.state.cfg
    denied = _admin_guard(cfg, body.admin_username, body.admin_password)
    if denied is not None:
        return denied
    user = request.app.state.db.update_model_config(
        username,
        model_base_url=body.model_base_url,
        model_api_key=body.model_api_key,
    )
    if user is None:
        return JSONResponse(
            status_code=404,
            content={"error": "user_not_found", "message": "User not found"},
        )
    return _public(user)


@router.post("/users/{username}/deactivate")
def deactivate_user(username: str, body: DeactivateUserRequest, request: Request):
    cfg = request.app.state.cfg
    denied = _admin_guard(cfg, body.admin_username, body.admin_password)
    if denied is not None:
        return denied
    user = request.app.state.db.deactivate_user(username)
    if user is None:
        return JSONResponse(
            status_code=404,
            content={"error": "user_not_found", "message": "User not found"},
        )
    return _public(user)
