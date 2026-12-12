"""Password hashing and login token helpers."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass

from .config import AppConfig
from .db import Database, UserRow


PBKDF2_ITERATIONS = 200_000


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Return (hex_hash, hex_salt) for a plaintext password."""
    salt_bytes = bytes.fromhex(salt) if salt else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        PBKDF2_ITERATIONS,
    )
    return digest.hex(), salt_bytes.hex()


def verify_password(password: str, password_hash: str, password_salt: str) -> bool:
    candidate, _ = hash_password(password, password_salt)
    return hmac.compare_digest(candidate, password_hash)


def new_token() -> str:
    return secrets.token_urlsafe(32)


@dataclass(frozen=True)
class AuthContext:
    user: UserRow
    token: str
    expires_at: float


class AuthError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def authenticate_user(db: Database, username: str, password: str) -> UserRow:
    user = db.get_user_by_username(username)
    if user is None or not user.active:
        raise AuthError("account_invalid", "Account is invalid or deactivated")
    if not verify_password(password, user.password_hash, user.password_salt):
        raise AuthError("login_failed", "Username or password is incorrect")
    return user


def issue_token(db: Database, cfg: AppConfig, user: UserRow) -> AuthContext:
    token = new_token()
    expires_at = time.time() + cfg.token.ttl_days * 86400
    db.insert_token(token=token, user_id=user.id, expires_at=expires_at)
    return AuthContext(user=user, token=token, expires_at=expires_at)


def resolve_bearer(db: Database, authorization: str | None) -> AuthContext:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError("unauthorized", "Missing or invalid Authorization header")
    token = authorization[7:].strip()
    if not token:
        raise AuthError("unauthorized", "Missing or invalid Authorization header")
    row = db.get_token(token)
    if row is None or row.revoked or row.expires_at <= time.time():
        raise AuthError("unauthorized", "Token is missing, revoked, or expired")
    user = db.get_user_by_id(row.user_id)
    if user is None or not user.active:
        raise AuthError("unauthorized", "Token is missing, revoked, or expired")
    return AuthContext(user=user, token=token, expires_at=row.expires_at)


def verify_admin(cfg: AppConfig, username: str, password: str) -> None:
    ok_user = hmac.compare_digest(username, cfg.admin.username)
    ok_pass = hmac.compare_digest(password, cfg.admin.password)
    if not (ok_user and ok_pass):
        raise AuthError("admin_unauthorized", "Admin credentials are invalid")
