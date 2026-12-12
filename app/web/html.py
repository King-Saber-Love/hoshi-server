"""HTML builders for the admin console (no Jinja2)."""
from __future__ import annotations

import html
from typing import Any


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def page(title: str, body: str, *, flash: str | None = None, error: str | None = None) -> str:
    flash_html = f'<div class="flash">{_esc(flash)}</div>' if flash else ""
    error_html = f'<div class="error">{_esc(error)}</div>' if error else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_esc(title)} · hoshi-server</title>
  <style>
    :root {{
      --bg: #0f1419;
      --panel: #1a2332;
      --border: #2d3a4d;
      --text: #e7ecf3;
      --muted: #9aa8bc;
      --accent: #5b8cff;
      --danger: #e35d6a;
      --ok: #3ecf8e;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 1rem 1.5rem;
      border-bottom: 1px solid var(--border);
      background: var(--panel);
    }}
    header a {{ color: var(--text); text-decoration: none; margin-right: 1rem; }}
    header .brand {{ font-weight: 600; }}
    main {{ max-width: 960px; margin: 1.5rem auto; padding: 0 1rem; }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1.25rem;
      margin-bottom: 1rem;
    }}
    h1 {{ font-size: 1.35rem; margin: 0 0 1rem; }}
    h2 {{ font-size: 1.1rem; margin: 0 0 0.75rem; }}
    label {{ display: block; margin: 0.75rem 0 0.25rem; color: var(--muted); font-size: 0.9rem; }}
    input[type=text], input[type=password], input[type=url] {{
      width: 100%;
      padding: 0.55rem 0.7rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: #0d1218;
      color: var(--text);
    }}
    .row {{ display: flex; gap: 0.75rem; flex-wrap: wrap; margin-top: 1rem; }}
    button, .btn {{
      appearance: none;
      border: 0;
      border-radius: 6px;
      padding: 0.5rem 0.9rem;
      background: var(--accent);
      color: white;
      cursor: pointer;
      text-decoration: none;
      font-size: 0.95rem;
    }}
    .btn-secondary {{ background: #3a4a63; }}
    .btn-danger {{ background: var(--danger); }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ text-align: left; padding: 0.55rem 0.4rem; border-bottom: 1px solid var(--border); font-size: 0.95rem; }}
    th {{ color: var(--muted); font-weight: 500; }}
    .badge {{
      display: inline-block;
      padding: 0.1rem 0.45rem;
      border-radius: 999px;
      font-size: 0.8rem;
    }}
    .badge-ok {{ background: rgba(62, 207, 142, 0.15); color: var(--ok); }}
    .badge-off {{ background: rgba(227, 93, 106, 0.15); color: var(--danger); }}
    .flash {{ background: rgba(62, 207, 142, 0.12); border: 1px solid rgba(62, 207, 142, 0.35); color: var(--ok); padding: 0.7rem 0.9rem; border-radius: 8px; margin-bottom: 1rem; }}
    .error {{ background: rgba(227, 93, 106, 0.12); border: 1px solid rgba(227, 93, 106, 0.35); color: var(--danger); padding: 0.7rem 0.9rem; border-radius: 8px; margin-bottom: 1rem; }}
    .muted {{ color: var(--muted); font-size: 0.9rem; }}
    .login-wrap {{ max-width: 420px; margin: 4rem auto; padding: 0 1rem; }}
  </style>
</head>
<body>
{body.replace("__FLASH__", flash_html).replace("__ERROR__", error_html)}
</body>
</html>
"""


def login_page(*, error: str | None = None) -> str:
    body = f"""
<div class="login-wrap">
  <div class="card">
    <h1>hoshi-server 管理后台</h1>
    <p class="muted">使用配置文件中的超级管理员账号登录。</p>
    __ERROR__
    <form method="post" action="/admin/login">
      <label for="username">用户名</label>
      <input id="username" name="username" type="text" autocomplete="username" required />
      <label for="password">密码</label>
      <input id="password" name="password" type="password" autocomplete="current-password" required />
      <div class="row">
        <button type="submit">登录</button>
      </div>
    </form>
  </div>
</div>
"""
    return page("登录", body, error=error)


def shell_layout(content: str, *, username: str) -> str:
    return f"""
<header>
  <div>
    <span class="brand">hoshi-server</span>
    <a href="/admin/users">用户管理</a>
    <a href="/admin/users/new">创建用户</a>
  </div>
  <div>
    <span class="muted">{_esc(username)}</span>
    <form method="post" action="/admin/logout" style="display:inline;margin-left:0.75rem;">
      <button type="submit" class="btn-secondary">退出</button>
    </form>
  </div>
</header>
<main>
  __FLASH__
  __ERROR__
  {content}
</main>
"""


def users_page(users: list[Any], *, username: str, flash: str | None = None, error: str | None = None) -> str:
    rows = []
    for u in users:
        status = (
            '<span class="badge badge-ok">启用</span>'
            if u.active
            else '<span class="badge badge-off">停用</span>'
        )
        actions = []
        actions.append(f'<a class="btn btn-secondary" href="/admin/users/{_esc(u.username)}/model-config">模型配置</a>')
        if u.active:
            actions.append(
                f"""<form method="post" action="/admin/users/{_esc(u.username)}/deactivate" style="display:inline;"
                onsubmit="return confirm('确认停用用户 {_esc(u.username)}？已有登录 token 将立即作废。');">
                <button type="submit" class="btn-danger">停用</button></form>"""
            )
        rows.append(
            f"<tr><td>{_esc(u.username)}</td><td>{status}</td>"
            f"<td>{_esc(u.model_base_url)}</td>"
            f"<td>{'已设置' if u.model_api_key else '未设置'}</td>"
            f"<td>{''.join(actions)}</td></tr>"
        )
    table = "\n".join(rows) if rows else '<tr><td colspan="5" class="muted">暂无用户</td></tr>'
    content = f"""
<div class="card">
  <div class="row" style="justify-content:space-between;align-items:center;margin-top:0;">
    <h1 style="margin:0;">用户管理</h1>
    <a class="btn" href="/admin/users/new">创建用户</a>
  </div>
  <p class="muted">创建、查询用户，设置模型地址与密钥，停用账号。</p>
  <table>
    <thead>
      <tr><th>用户名</th><th>状态</th><th>模型地址</th><th>模型密钥</th><th>操作</th></tr>
    </thead>
    <tbody>
      {table}
    </tbody>
  </table>
</div>
"""
    return page("用户管理", shell_layout(content, username=username), flash=flash, error=error)


def create_user_page(*, username: str, error: str | None = None) -> str:
    content = """
<div class="card">
  <h1>创建用户</h1>
  <form method="post" action="/admin/users/new">
    <label for="username">用户名</label>
    <input id="username" name="username" type="text" required />
    <label for="password">登录密码</label>
    <input id="password" name="password" type="password" required />
    <label for="model_base_url">模型地址</label>
    <input id="model_base_url" name="model_base_url" type="url" placeholder="https://api.example.com/v1" required />
    <label for="model_api_key">模型密钥</label>
    <input id="model_api_key" name="model_api_key" type="password" required />
    <div class="row">
      <button type="submit">创建</button>
      <a class="btn btn-secondary" href="/admin/users">返回</a>
    </div>
  </form>
</div>
"""
    return page("创建用户", shell_layout(content, username=username), error=error)


def model_config_page(
    user: Any,
    *,
    admin_username: str,
    flash: str | None = None,
    error: str | None = None,
) -> str:
    content = f"""
<div class="card">
  <h1>模型配置 · {_esc(user.username)}</h1>
  <p class="muted">状态：{"启用" if user.active else "停用"}。保存后会更新该用户的模型地址与密钥。</p>
  <form method="post" action="/admin/users/{_esc(user.username)}/model-config">
    <label for="model_base_url">模型地址</label>
    <input id="model_base_url" name="model_base_url" type="url" value="{_esc(user.model_base_url)}" required />
    <label for="model_api_key">模型密钥</label>
    <input id="model_api_key" name="model_api_key" type="password" placeholder="输入新密钥（必填）" required />
    <div class="row">
      <button type="submit">保存</button>
      <a class="btn btn-secondary" href="/admin/users">返回</a>
    </div>
  </form>
</div>
"""
    return page(
        f"模型配置 · {user.username}",
        shell_layout(content, username=admin_username),
        flash=flash,
        error=error,
    )
