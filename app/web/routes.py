"""Server-rendered admin console for user and model-config management."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..auth import hash_password, verify_admin, AuthError
from . import html as pages
from .session import (
    clear_session_cookie,
    parse_urlencoded_form,
    read_admin_session,
    set_session_cookie,
)

router = APIRouter(tags=["admin-ui"])


def _redirect_users(flash: str | None = None) -> RedirectResponse:
    url = "/admin/users"
    if flash:
        from urllib.parse import quote

        url = f"/admin/users?flash={quote(flash)}"
    return RedirectResponse(url=url, status_code=303)


@router.get("/")
def root_redirect():
    return RedirectResponse(url="/admin/users", status_code=303)


@router.get("/admin")
@router.get("/admin/")
def admin_root():
    return RedirectResponse(url="/admin/users", status_code=303)


@router.get("/admin/login", response_class=HTMLResponse)
def login_get(request: Request):
    if read_admin_session(request) is not None:
        return RedirectResponse(url="/admin/users", status_code=303)
    return HTMLResponse(pages.login_page())


@router.post("/admin/login")
async def login_post(request: Request):
    cfg = request.app.state.cfg
    form = await parse_urlencoded_form(request)
    username = (form.get("username") or "").strip()
    password = form.get("password") or ""
    try:
        verify_admin(cfg, username, password)
    except AuthError:
        return HTMLResponse(pages.login_page(error="管理员账号或密码不正确。"), status_code=401)
    response = RedirectResponse(url="/admin/users", status_code=303)
    set_session_cookie(response, cfg, cfg.admin.username)
    return response


@router.post("/admin/logout")
async def logout_post():
    response = RedirectResponse(url="/admin/login", status_code=303)
    clear_session_cookie(response)
    return response


@router.get("/admin/users", response_class=HTMLResponse)
def users_list(request: Request, flash: str | None = None):
    session = read_admin_session(request)
    if session is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    users = request.app.state.db.list_users()
    return HTMLResponse(
        pages.users_page(users, username=session.username, flash=flash)
    )


@router.get("/admin/users/new", response_class=HTMLResponse)
def users_new_get(request: Request):
    session = read_admin_session(request)
    if session is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    return HTMLResponse(pages.create_user_page(username=session.username))


@router.post("/admin/users/new")
async def users_new_post(request: Request):
    session = read_admin_session(request)
    if session is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    form = await parse_urlencoded_form(request)
    username = (form.get("username") or "").strip()
    password = form.get("password") or ""
    model_base_url = (form.get("model_base_url") or "").strip()
    model_api_key = form.get("model_api_key") or ""
    if not username or not password or not model_base_url or not model_api_key:
        return HTMLResponse(
            pages.create_user_page(
                username=session.username,
                error="请填写用户名、密码、模型地址和模型密钥。",
            ),
            status_code=400,
        )
    db = request.app.state.db
    if db.get_user_by_username(username) is not None:
        return HTMLResponse(
            pages.create_user_page(
                username=session.username,
                error="用户名已存在。",
            ),
            status_code=409,
        )
    password_hash, password_salt = hash_password(password)
    try:
        db.create_user(
            username=username,
            password_hash=password_hash,
            password_salt=password_salt,
            model_base_url=model_base_url,
            model_api_key=model_api_key,
        )
    except sqlite3.IntegrityError:
        return HTMLResponse(
            pages.create_user_page(
                username=session.username,
                error="用户名已存在。",
            ),
            status_code=409,
        )
    return _redirect_users(flash=f"已创建用户 {username}")


@router.get("/admin/users/{username}/model-config", response_class=HTMLResponse)
def model_config_get(username: str, request: Request):
    session = read_admin_session(request)
    if session is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    user = request.app.state.db.get_user_by_username(username)
    if user is None:
        return HTMLResponse(
            pages.users_page(
                request.app.state.db.list_users(),
                username=session.username,
                error="用户不存在。",
            ),
            status_code=404,
        )
    return HTMLResponse(
        pages.model_config_page(user, admin_username=session.username)
    )


@router.post("/admin/users/{username}/model-config")
async def model_config_post(username: str, request: Request):
    session = read_admin_session(request)
    if session is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    db = request.app.state.db
    user = db.get_user_by_username(username)
    if user is None:
        return HTMLResponse(
            pages.users_page(
                db.list_users(),
                username=session.username,
                error="用户不存在。",
            ),
            status_code=404,
        )
    form = await parse_urlencoded_form(request)
    model_base_url = (form.get("model_base_url") or "").strip()
    model_api_key = form.get("model_api_key") or ""
    if not model_base_url or not model_api_key:
        return HTMLResponse(
            pages.model_config_page(
                user,
                admin_username=session.username,
                error="请填写模型地址和模型密钥。",
            ),
            status_code=400,
        )
    updated = db.update_model_config(
        username,
        model_base_url=model_base_url,
        model_api_key=model_api_key,
    )
    if updated is None:
        return HTMLResponse(
            pages.users_page(
                db.list_users(),
                username=session.username,
                error="用户不存在。",
            ),
            status_code=404,
        )
    return _redirect_users(flash=f"已更新 {username} 的模型配置")


@router.post("/admin/users/{username}/deactivate")
async def deactivate_post(username: str, request: Request):
    session = read_admin_session(request)
    if session is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    db = request.app.state.db
    user = db.deactivate_user(username)
    if user is None:
        return HTMLResponse(
            pages.users_page(
                db.list_users(),
                username=session.username,
                error="用户不存在。",
            ),
            status_code=404,
        )
    return _redirect_users(flash=f"已停用用户 {username}，相关登录 token 已作废")
