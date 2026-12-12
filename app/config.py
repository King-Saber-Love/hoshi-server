"""Load hoshi-server configuration from config/hoshi.yml."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = ROOT / "config" / "hoshi.yml"


@dataclass(frozen=True)
class AdminConfig:
    username: str
    password: str


@dataclass(frozen=True)
class ServerConfig:
    host: str
    port: int
    database: Path


@dataclass(frozen=True)
class TokenConfig:
    ttl_days: int


@dataclass(frozen=True)
class AppConfig:
    admin: AdminConfig
    server: ServerConfig
    token: TokenConfig
    config_path: Path


def _require_mapping(data: Any, label: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be a mapping")
    return data


def load_config(path: Path | None = None) -> AppConfig:
    """Load and validate configuration from YAML."""
    config_path = path or DEFAULT_CONFIG_PATH
    if not config_path.is_file():
        example = config_path.with_name("hoshi.yml.example")
        raise FileNotFoundError(
            f"Missing config file: {config_path}. "
            f"Copy {example} to {config_path.name} and set admin credentials."
        )
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    data = _require_mapping(raw, "root")
    admin_raw = _require_mapping(data.get("admin"), "admin")
    server_raw = _require_mapping(data.get("server"), "server")
    token_raw = _require_mapping(data.get("token") or {"ttl_days": 7}, "token")

    username = str(admin_raw.get("username") or "").strip()
    password = str(admin_raw.get("password") or "")
    if not username or not password:
        raise ValueError("admin.username and admin.password are required")

    host = str(server_raw.get("host") or "127.0.0.1")
    port = int(server_raw.get("port") or 8787)
    database = Path(str(server_raw.get("database") or "data/hoshi.db"))
    if not database.is_absolute():
        database = (ROOT / database).resolve()

    ttl_days = int(token_raw.get("ttl_days") or 7)
    if ttl_days < 1:
        raise ValueError("token.ttl_days must be >= 1")

    return AppConfig(
        admin=AdminConfig(username=username, password=password),
        server=ServerConfig(host=host, port=port, database=database),
        token=TokenConfig(ttl_days=ttl_days),
        config_path=config_path,
    )
