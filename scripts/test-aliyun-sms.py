#!/usr/bin/env python3
"""阿里云短信连通性自测（只用标准库，不装 SDK）。

用途：在把 AK / 签名 / 模板填进 Logto 之前，先确认这三样东西真的能用。
签名算法与 Logto 的 connector-aliyun-sms 一致（RPC 风格 v1，HMAC-SHA1）。

用法：
    export ALIYUN_AK_ID=LTAI...
    export ALIYUN_AK_SECRET=...
    export ALIYUN_SMS_SIGN=专注网
    export ALIYUN_SMS_TEMPLATE=SMS_123456789
    python3 test-aliyun-sms.py 13800138000

可选：
    --code 123456      指定验证码（默认随机 6 位）
    --dry-run          只打印将要发送的请求和签名，不真的发（不花钱）

真实发送一条按阿里云价目计费（验证码短信约 0.045 元/条）。
"""

import base64
import hashlib
import hmac
import json
import os
import random
import sys
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone

ENDPOINT = "https://dysmsapi.aliyuncs.com/"


def percent_encode(value: str) -> str:
    """阿里云 RPC 签名要求的百分号编码。"""
    encoded = urllib.parse.quote(str(value), safe="")
    return encoded.replace("+", "%20").replace("*", "%2A").replace("%7E", "~")


def sign(params: dict, secret: str) -> str:
    canonical = "&".join(
        f"{percent_encode(k)}={percent_encode(v)}" for k, v in sorted(params.items())
    )
    string_to_sign = f"POST&%2F&{percent_encode(canonical)}"
    digest = hmac.new(
        f"{secret}&".encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha1
    ).digest()
    return base64.b64encode(digest).decode("utf-8")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    dry_run = "--dry-run" in flags

    if len(args) != 1:
        print(__doc__)
        return 2
    phone = args[0]

    code = "123456"
    if "--code" in flags:
        code = sys.argv[sys.argv.index("--code") + 1]

    ak_id = os.environ.get("ALIYUN_AK_ID", "")
    ak_secret = os.environ.get("ALIYUN_AK_SECRET", "")
    sign_name = os.environ.get("ALIYUN_SMS_SIGN", "")
    template = os.environ.get("ALIYUN_SMS_TEMPLATE", "")

    missing = [
        name
        for name, value in (
            ("ALIYUN_AK_ID", ak_id),
            ("ALIYUN_AK_SECRET", ak_secret),
            ("ALIYUN_SMS_SIGN", sign_name),
            ("ALIYUN_SMS_TEMPLATE", template),
        )
        if not value
    ]
    if missing:
        print("缺少环境变量: " + ", ".join(missing))
        return 2

    params = {
        "AccessKeyId": ak_id,
        "Action": "SendSms",
        "Format": "JSON",
        "PhoneNumbers": phone,
        "RegionId": "cn-hangzhou",
        "SignName": sign_name,
        "SignatureMethod": "HMAC-SHA1",
        "SignatureNonce": str(uuid.uuid4()),
        "SignatureVersion": "1.0",
        "TemplateCode": template,
        "TemplateParam": json.dumps({"code": code}, ensure_ascii=False),
        "Timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "Version": "2017-05-25",
    }
    params["Signature"] = sign(params, ak_secret)
    body = "&".join(
        f"{percent_encode(k)}={percent_encode(v)}" for k, v in params.items()
    ).encode("utf-8")

    print("手机号   :", phone)
    print("签名     :", sign_name)
    print("模板     :", template)
    print("验证码   :", code)
    if dry_run:
        print("\n[dry-run] POST body（不含 AK Secret，签名已按 POST 计算）:")
        print(body.decode("utf-8"))
        return 0

    print("\n正在发送…")
    request = urllib.request.Request(  # noqa: S310
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as resp:  # noqa: S310
            response_body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        # 阿里云把业务错误也放在 4xx 的 body 里，照样解析
        response_body = error.read().decode("utf-8")
    except Exception as error:  # noqa: BLE001
        print("请求失败:", error)
        return 1

    print("响应:", response_body)
    data = json.loads(response_body)
    if data.get("Code") == "OK":
        print("\n✅ 发送成功，请检查手机")
        print("   BizId:", data.get("BizId"))
        return 0

    print("\n❌ 发送失败，常见原因：")
    hints = {
        "InvalidAccessKeyId.NotFound": "AccessKey ID 写错或已被删除",
        "SignatureDoesNotMatch": "AccessKey Secret 写错",
        "isv.SMS_SIGNATURE_ILLEGAL": "签名不存在或未审核通过",
        "isv.SMS_TEMPLATE_ILLEGAL": "模板 CODE 不存在或未审核通过",
        "isv.MOBILE_NUMBER_ILLEGAL": "手机号格式不对",
        "isv.BUSINESS_LIMIT_CONTROL": "触发流控，稍后再试",
        "isv.AMOUNT_NOT_ENOUGH": "账户余额不足，需要充值短信套餐",
        "isv.INVALID_PARAMETERS": "模板参数不匹配（模板里要有 ${code} 占位符）",
    }
    print("  ", hints.get(data.get("Code"), "对照阿里云错误码文档排查"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
