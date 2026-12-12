# hoshi-server

Enterprise login, per-user model-config, and admin console for hoshi harness.

## Stack

- Python 3
- FastAPI
- SQLite
- Server-rendered HTML admin UI (no separate frontend build)

## Quick start

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
copy config\hoshi.yml.example config\hoshi.yml
# Edit config/hoshi.yml — set admin username/password and listen address
uvicorn app.main:app --host 127.0.0.1 --port 8787
```

Open the admin console: http://127.0.0.1:8787/admin/login

Sign in with the super-admin credentials from the `admin` section of `config/hoshi.yml`.

## Config

Global config file: `config/hoshi.yml` (repo ships only `config/hoshi.yml.example`).

## User API

These three endpoints are part of the client contract and must stay stable:

| Method | Path | Notes |
|--------|------|-------|
| POST | /api/v1/user/login | username/password; returns token and expires_at |
| POST | /api/v1/user/logout | Authorization Bearer token; revokes that token immediately |
| GET | /api/v1/user/model-config | Bearer token; returns model base URL and API key |

Login failure (bad password) and invalid account (missing or deactivated) return distinct error codes.

## Admin console

| Method | Path | Notes |
|--------|------|-------|
| GET | /admin/login | Super-admin login page |
| POST | /admin/login | Form login; sets HttpOnly session cookie |
| POST | /admin/logout | Clears session cookie |
| GET | /admin/users | User list |
| GET/POST | /admin/users/new | Create user with model base URL and API key |
| GET/POST | /admin/users/{username}/model-config | Update model config |
| POST | /admin/users/{username}/deactivate | Deactivate user and revoke all of their tokens |

Admin console login uses only the config-file super admin. There is no separate admin user table in this phase.

## Admin JSON API

Prefix: `/api/v1/admin/`. Intended for automation and tests. Credentials go in the JSON body (`admin_username`, `admin_password`), never in query strings.

| Method | Path | Notes |
|--------|------|-------|
| POST | /api/v1/admin/users | create user with model base URL and API key |
| POST | /api/v1/admin/users/list | list users (no secrets) |
| POST | /api/v1/admin/users/{username}/get | get one user (no secrets) |
| PATCH | /api/v1/admin/users/{username}/model-config | update model config |
| POST | /api/v1/admin/users/{username}/deactivate | deactivate user and revoke all of their tokens |

## Token rules

- Default TTL 7 days (configurable)
- Logout, expiry, or deactivation invalidate the token; user must log in again
- User passwords are stored as PBKDF2-SHA256 hashes only

## Tests

```bash
pytest -q
```
