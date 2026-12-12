"""User-facing login, logout, and model-config routes."""
from __future__ import annotations

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse

from ..auth import AuthError, authenticate_user, issue_token, resolve_bearer
from ..schemas import LoginRequest, LoginResponse, ModelConfigResponse

router = APIRouter(prefix="/api/v1/user", tags=["user"])


@router.post("/login")
def login(body: LoginRequest, request: Request):
    db = request.app.state.db
    cfg = request.app.state.cfg
    try:
        user = authenticate_user(db, body.username, body.password)
        issued = issue_token(db, cfg, user)
    except AuthError as exc:
        status = 401 if exc.code == "login_failed" else 403
        return JSONResponse(
            status_code=status,
            content={"error": exc.code, "message": exc.message},
        )
    return LoginResponse(
        token=issued.token,
        expires_at=issued.expires_at,
        username=user.username,
    )


@router.post("/logout")
def logout(request: Request, authorization: str | None = Header(default=None)):
    db = request.app.state.db
    try:
        ctx = resolve_bearer(db, authorization)
    except AuthError as exc:
        return JSONResponse(
            status_code=401,
            content={"error": exc.code, "message": exc.message},
        )
    db.revoke_token(ctx.token)
    return {"ok": True}


@router.get("/model-config")
def model_config(request: Request, authorization: str | None = Header(default=None)):
    db = request.app.state.db
    try:
        ctx = resolve_bearer(db, authorization)
    except AuthError as exc:
        return JSONResponse(
            status_code=401,
            content={"error": exc.code, "message": exc.message},
        )
    return ModelConfigResponse(
        base_url=ctx.user.model_base_url,
        api_key=ctx.user.model_api_key,
    )
