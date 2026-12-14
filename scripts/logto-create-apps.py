#!/usr/bin/env python3
"""在 default 租户创建 Web / Android / Windows 三个应用，并打印客户端信息。"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://admin.auth.focus.beer/oidc/token"
API = "https://auth.focus.beer/api"
RESOURCE = "https://default.logto.app/api"
CLIENT_ID = "m-default"
CLIENT_SECRET = os.environ["LOGTO_M_DEFAULT_SECRET"]   # 从环境变量取，勿写死

APPS = [
    {
        "name": "focus-web",
        "type": "SPA",
        "description": "focus.beer 官网 + 各 Web 应用",
        "oidcClientMetadata": {
            "redirectUris": ["https://focus.beer/callback", "http://localhost:5173/callback"],
            "postLogoutRedirectUris": ["https://focus.beer/", "http://localhost:5173/"],
        },
    },
    {
        "name": "focus-android",
        "type": "Native",
        "description": "Android 客户端（AppAuth + 自定义 scheme）",
        "oidcClientMetadata": {
            "redirectUris": ["io.focus.app:/callback"],
            "postLogoutRedirectUris": ["io.focus.app:/"],
        },
    },
    {
        "name": "focus-windows",
        "type": "Native",
        "description": "Windows 桌面端（系统浏览器 + 回环地址）",
        "oidcClientMetadata": {
            "redirectUris": ["http://127.0.0.1:17890/callback"],
            "postLogoutRedirectUris": ["http://127.0.0.1:17890/"],
        },
    },
]


def token() -> str:
    data = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "resource": RESOURCE,
            "scope": "all",
        }
    ).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())["access_token"]


def call(tok: str, method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            return error.code, json.loads(raw)
        except json.JSONDecodeError:
            return error.code, raw.decode("utf-8", "replace")


def main() -> None:
    tok = token()
    status, existing = call(tok, "GET", "/applications")
    by_name = {a.get("name"): a for a in (existing or [])} if isinstance(existing, list) else {}
    print(f"现有应用 {len(by_name)} 个: {list(by_name)}")

    for spec in APPS:
        if spec["name"] in by_name:
            app = by_name[spec["name"]]
            print(f"\n[{spec['name']}] 已存在")
        else:
            status, app = call(tok, "POST", "/applications", spec)
            print(f"\n[{spec['name']}] 创建 -> {status}")
            if status != 200:
                print("   ", json.dumps(app, ensure_ascii=False)[:400])
                continue
        print("   client_id    :", app.get("id"))
        print("   client_secret:", app.get("secret"))
        print("   type         :", app.get("type"))
        meta = app.get("oidcClientMetadata") or {}
        print("   redirectUris :", meta.get("redirectUris"))


if __name__ == "__main__":
    main()
