#!/usr/bin/env python3
"""Logto ↔ 阿里云号码认证服务（短信认证）中转。

为什么要它：Logto 内置的「阿里云短信」连接器走 dysmsapi（需要资质+自建签名模板），
而本账号用的是号码认证服务的 SendSmsVerifyCode（系统赠送签名 + 赠送模板 100001）。

链路：
    Logto（HTTP SMS 连接器） --POST /send--> 本服务 --SendSmsVerifyCode--> 阿里云

请求体（Logto 固定格式）：
    {"to": "18772851729", "type": "SignIn", "payload": {"code": "123456"}, "ip": "..."}

只依赖 Python 标准库。
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AK_ID = os.environ.get("ALIYUN_AK_ID", "")
AK_SECRET = os.environ.get("ALIYUN_AK_SECRET", "")
SIGN_NAME = os.environ.get("ALIYUN_SMS_SIGN", "恒创联众")
TEMPLATE_CODE = os.environ.get("ALIYUN_SMS_TEMPLATE", "100001")
BRIDGE_TOKEN = os.environ.get("BRIDGE_TOKEN", "")
PORT = int(os.environ.get("PORT", "8080"))
CODE_TTL_MINUTES = os.environ.get("CODE_TTL_MINUTES", "5")
ENDPOINT = "https://dypnsapi.aliyuncs.com/"


def pct(value) -> str:
    return (
        urllib.parse.quote(str(value), safe="")
        .replace("+", "%20")
        .replace("*", "%2A")
        .replace("%7E", "~")
    )


def aliyun_call(action: str, params: dict) -> dict:
    base = {
        "AccessKeyId": AK_ID,
        "Action": action,
        "Format": "JSON",
        "SignatureMethod": "HMAC-SHA1",
        "SignatureNonce": str(uuid.uuid4()),
        "SignatureVersion": "1.0",
        "Version": "2017-05-25",
        "RegionId": "cn-hangzhou",
        "Timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    base.update(params)
    canonical = "&".join(f"{pct(k)}={pct(v)}" for k, v in sorted(base.items()))
    string_to_sign = f"POST&%2F&{pct(canonical)}"
    digest = hmac.new(
        f"{AK_SECRET}&".encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha1
    ).digest()
    base["Signature"] = base64.b64encode(digest).decode("utf-8")

    body = "&".join(f"{pct(k)}={pct(v)}" for k, v in base.items()).encode("utf-8")
    request = urllib.request.Request(  # noqa: S310
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return json.loads(error.read().decode("utf-8"))


def send_code(phone: str, code: str) -> tuple[int, dict]:
    if not AK_ID or not AK_SECRET:
        return 500, {"ok": False, "error": "服务端缺少 ALIYUN_AK_ID / ALIYUN_AK_SECRET"}

    # Logto 可能传 +8618772851729 / 8618772851729 / 带空格分隔，统一成大陆 11 位
    normalized = "".join(ch for ch in phone if ch.isdigit())
    if len(normalized) > 11 and normalized.startswith("86"):
        normalized = normalized[2:]
    if len(normalized) != 11 or not normalized.startswith("1"):
        return 400, {"ok": False, "error": f"手机号格式不支持: {phone}"}

    template_param = json.dumps(
        {"code": code, "min": CODE_TTL_MINUTES}, ensure_ascii=False
    )
    result = aliyun_call(
        "SendSmsVerifyCode",
        {
            "PhoneNumber": normalized,
            "SignName": SIGN_NAME,
            "TemplateCode": TEMPLATE_CODE,
            "TemplateParam": template_param,
        },
    )
    code_ok = result.get("Code") == "OK" and result.get("Success") is True
    print(
        f"[send] phone_raw={phone} normalized={normalized} "
        f"aliyun_code={result.get('Code')} msg={result.get('Message')}",
        flush=True,
    )
    if code_ok:
        return 200, {"ok": True, "requestId": result.get("RequestId")}
    # 把阿里云原始错误码透出去，方便在 Logto 侧排查
    return 502, {
        "ok": False,
        "aliyunCode": result.get("Code"),
        "message": result.get("Message"),
        "requestId": result.get("RequestId"),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "sms-bridge/1.0"

    def log_message(self, fmt, *args):  # noqa: A003
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/healthz":
            self._json(200, {"ok": True, "sign": SIGN_NAME, "template": TEMPLATE_CODE})
        else:
            self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/send":
            self._json(404, {"ok": False, "error": "not found"})
            return

        if BRIDGE_TOKEN:
            expected = f"Bearer {BRIDGE_TOKEN}"
            if self.headers.get("Authorization", "") != expected:
                self._json(401, {"ok": False, "error": "unauthorized"})
                return

        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"ok": False, "error": "invalid json"})
            return

        phone = str(body.get("to") or "").strip()
        payload = body.get("payload") or {}
        code = str(payload.get("code") or "").strip()

        if not phone or not code:
            self._json(400, {"ok": False, "error": "'to' 和 'payload.code' 必填"})
            return

        status, result = send_code(phone, code)
        self._json(status, result)


if __name__ == "__main__":
    print(
        f"sms-bridge 启动: port={PORT} sign={SIGN_NAME} template={TEMPLATE_CODE} "
        f"token={'set' if BRIDGE_TOKEN else 'off'}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
