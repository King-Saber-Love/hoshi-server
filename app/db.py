"""SQLite persistence for users, tokens, and model configs."""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  password_salt TEXT NOT NULL,
  model_base_url TEXT NOT NULL,
  model_api_key TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS tokens (
  token TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  expires_at REAL NOT NULL,
  revoked INTEGER NOT NULL DEFAULT 0,
  created_at REAL NOT NULL,
  FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_tokens_user_id ON tokens(user_id);
"""


@dataclass(frozen=True)
class UserRow:
    id: int
    username: str
    password_hash: str
    password_salt: str
    model_base_url: str
    model_api_key: str
    active: bool
    created_at: float
    updated_at: float


@dataclass(frozen=True)
class TokenRow:
    token: str
    user_id: int
    expires_at: float
    revoked: bool
    created_at: float


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def _user_from_row(self, row: sqlite3.Row | None) -> UserRow | None:
        if row is None:
            return None
        return UserRow(
            id=int(row["id"]),
            username=str(row["username"]),
            password_hash=str(row["password_hash"]),
            password_salt=str(row["password_salt"]),
            model_base_url=str(row["model_base_url"]),
            model_api_key=str(row["model_api_key"]),
            active=bool(row["active"]),
            created_at=float(row["created_at"]),
            updated_at=float(row["updated_at"]),
        )

    def create_user(
        self,
        *,
        username: str,
        password_hash: str,
        password_salt: str,
        model_base_url: str,
        model_api_key: str,
    ) -> UserRow:
        now = time.time()
        cur = self._conn.execute(
            """
            INSERT INTO users (
              username, password_hash, password_salt,
              model_base_url, model_api_key, active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (username, password_hash, password_salt, model_base_url, model_api_key, now, now),
        )
        self._conn.commit()
        user = self.get_user_by_id(int(cur.lastrowid))
        assert user is not None
        return user

    def get_user_by_username(self, username: str) -> UserRow | None:
        row = self._conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        return self._user_from_row(row)

    def get_user_by_id(self, user_id: int) -> UserRow | None:
        row = self._conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        return self._user_from_row(row)

    def list_users(self) -> list[UserRow]:
        rows = self._conn.execute(
            "SELECT * FROM users ORDER BY username COLLATE NOCASE"
        ).fetchall()
        return [u for r in rows if (u := self._user_from_row(r)) is not None]

    def update_model_config(
        self, username: str, *, model_base_url: str, model_api_key: str
    ) -> UserRow | None:
        now = time.time()
        cur = self._conn.execute(
            """
            UPDATE users
            SET model_base_url = ?, model_api_key = ?, updated_at = ?
            WHERE username = ?
            """,
            (model_base_url, model_api_key, now, username),
        )
        self._conn.commit()
        if cur.rowcount == 0:
            return None
        return self.get_user_by_username(username)

    def deactivate_user(self, username: str) -> UserRow | None:
        now = time.time()
        user = self.get_user_by_username(username)
        if user is None:
            return None
        self._conn.execute(
            "UPDATE users SET active = 0, updated_at = ? WHERE id = ?",
            (now, user.id),
        )
        self._conn.execute(
            "UPDATE tokens SET revoked = 1 WHERE user_id = ? AND revoked = 0",
            (user.id,),
        )
        self._conn.commit()
        return self.get_user_by_id(user.id)

    def insert_token(self, *, token: str, user_id: int, expires_at: float) -> TokenRow:
        now = time.time()
        self._conn.execute(
            """
            INSERT INTO tokens (token, user_id, expires_at, revoked, created_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (token, user_id, expires_at, now),
        )
        self._conn.commit()
        return TokenRow(
            token=token, user_id=user_id, expires_at=expires_at, revoked=False, created_at=now
        )

    def get_token(self, token: str) -> TokenRow | None:
        row = self._conn.execute(
            "SELECT * FROM tokens WHERE token = ?", (token,)
        ).fetchone()
        if row is None:
            return None
        return TokenRow(
            token=str(row["token"]),
            user_id=int(row["user_id"]),
            expires_at=float(row["expires_at"]),
            revoked=bool(row["revoked"]),
            created_at=float(row["created_at"]),
        )

    def revoke_token(self, token: str) -> bool:
        cur = self._conn.execute(
            "UPDATE tokens SET revoked = 1 WHERE token = ? AND revoked = 0",
            (token,),
        )
        self._conn.commit()
        return cur.rowcount > 0
