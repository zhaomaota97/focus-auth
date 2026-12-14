#!/usr/bin/env python3
"""在 default 租户上配置 SMS 连接器与登录体验，并回滚 admin 租户的误配置。"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://admin.auth.focus.beer/oidc/token"
BRIDGE_TOKEN = os.environ["BRIDGE_TOKEN"]   # 从环境变量取，勿写死

TENANTS = {
    # 名称: (API 基址, resource, client_id, client_secret)
    "default": (
        "https://auth.focus.beer/api",
        "https://default.logto.app/api",
        "m-default",
        os.environ["LOGTO_M_DEFAULT_SECRET"],
    ),
    "admin": (
        "https://admin.auth.focus.beer/api",
        "https://admin.logto.app/api",
        "m-admin",
        os.environ["LOGTO_M_ADMIN_SECRET"],
    ),
}


def token_for(name: str) -> str:
    _, resource, cid, secret = TENANTS[name]
    data = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": cid,
            "client_secret": secret,
            "resource": resource,
            "scope": "all",
        }
    ).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())["access_token"]


def call(name: str, token: str, method: str, path: str, body=None):
    base = TENANTS[name][0]
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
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


USERNAME_METHOD = {
    "identifier": "username",
    "password": True,
    "verificationCode": False,
    "isPasswordPrimary": True,
}
PHONE_METHOD = {
    "identifier": "phone",
    "password": False,
    "verificationCode": True,
    "isPasswordPrimary": False,
}


def main() -> None:
    # ---------- default 租户：连接器 ----------
    tok = token_for("default")
    status, connectors = call("default", tok, "GET", "/connectors")
    sms = [c for c in (connectors or []) if c.get("type") == "Sms"]
    print(f"[default] 现有 SMS 连接器 {len(sms)} 个")
    for c in sms:
        st, _ = call("default", tok, "DELETE", f"/connectors/{c['id']}")
        print(f"  删除旧连接器 {c['id']} -> {st}")

    status, created = call(
        "default",
        tok,
        "POST",
        "/connectors",
        {
            "connectorId": "http-sms",
            "config": {
                "endpoint": "http://sms-bridge:8080/send",
                "authorization": f"Bearer {BRIDGE_TOKEN}",
            },
            "metadata": {},
        },
    )
    print(f"[default] 创建 http-sms 连接器 -> {status}")
    if status != 200:
        print("   ", json.dumps(created, ensure_ascii=False)[:400])
    else:
        print("    id:", created.get("id"))

    # ---------- default 租户：登录体验 ----------
    status, sie = call("default", tok, "GET", "/sign-in-exp")
    patched = json.loads(json.dumps(sie))
    patched["signIn"] = {"methods": [USERNAME_METHOD, PHONE_METHOD]}
    patched["signUp"] = {"identifiers": ["username", "phone"], "password": True, "verify": True}
    status2, result = call("default", tok, "PATCH", "/sign-in-exp", patched)
    print(f"[default] 更新登录体验 -> {status2}")
    if status2 != 200:
        print("   ", json.dumps(result, ensure_ascii=False)[:400])

    status, sie2 = call("default", tok, "GET", "/sign-in-exp")
    print(
        "    signIn:",
        [m.get("identifier") for m in sie2.get("signIn", {}).get("methods", [])],
        "| signUp:",
        sie2.get("signUp", {}).get("identifiers"),
    )

    # ---------- 回滚 admin 租户的误配置 ----------
    atok = token_for("admin")
    status, aconn = call("admin", atok, "GET", "/connectors")
    for c in [x for x in (aconn or []) if x.get("type") == "Sms"]:
        st, _ = call("admin", atok, "DELETE", f"/connectors/{c['id']}")
        print(f"[admin] 删除误建的连接器 {c['id']} -> {st}")

    status, asie = call("admin", atok, "GET", "/sign-in-exp")
    apatched = json.loads(json.dumps(asie))
    apatched["signIn"] = {"methods": [USERNAME_METHOD]}
    apatched["signUp"] = {"identifiers": ["username"], "password": True, "verify": False}
    st, _ = call("admin", atok, "PATCH", "/sign-in-exp", apatched)
    print(f"[admin] 回滚登录体验 -> {st}")


if __name__ == "__main__":
    main()
