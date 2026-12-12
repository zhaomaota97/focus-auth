# focus-auth

统一账号系统，基于 [Logto](https://logto.io)（开源 OIDC 身份提供商）。给 focus.beer 下的 Web / Android / Windows 应用提供**同一套账号**，支持手机号短信验证码注册登录。

- 用户侧：<https://auth.focus.beer>（OIDC 发牌）
- 管理台：<https://admin.auth.focus.beer>（额外一层 basic auth，凭据在服务器 `.env`）

## 架构

```
各应用（Web / Android / Windows）
   │ OIDC + PKCE
   ▼
Traefik ──► auth.focus.beer  ──► logto:3001
                             └─► logto-postgres:5432（数据卷 logto-pg-data）
admin.auth.focus.beer ──► logto:3002（+ basic auth）
```

- 镜像：`svhd/logto:1.47.0` + `postgres:16-alpine`
- 部署：推 `main` → `focus-infra` 流水线（`type: compose`）。镜像在 GitHub runner 上拉齐后整体传到服务器，**服务器不访问 Docker Hub**
- 密钥：只在服务器 `/srv/stack/focus-auth/.env`（600），仓库里没有

## 服务器侧环境变量

`/srv/stack/focus-auth/.env`（**不要提交进仓库**）：

```ini
LOGTO_PG_PASSWORD=<数据库口令>
# htpasswd(apr1) 格式，$ 在 .env 里要写成 $$
LOGTO_ADMIN_BASICAUTH=admin:$$apr1$$....
```

改完 `.env` 后重跑一次 workflow 让容器重建生效。

## 首次初始化（只有一次）

1. 打开 <https://admin.auth.focus.beer>，先过 basic auth（凭据见 `.env` 里 `LOGTO_ADMIN_BASICAUTH` 对应的原始密码）。
2. 用你的邮箱注册 Logto 管理员账号（第一个注册的用户成为管理员）。
3. 进入 **Applications**，按端各建一个应用，拿到 `App ID` / `App Secret`：
   - Web SPA：Type 选 `Traditional Web` 或 `Single Page App`，Redirect URI 填 `https://<你的域名>/callback`
   - Android：Type 选 `Native`，Redirect URI 填 `io.logto.android://callback` 这类自定义 scheme
   - Windows 桌面：Type 选 `Native`，Redirect URI 填 `http://localhost:<随机端口>/callback`（系统浏览器 + 回环地址，PKCE）
4. 进入 **Connectors → SMS**，添加「阿里云短信服务」，填：
   | 字段 | 取值 |
   |---|---|
   | Access Key ID / Secret | 阿里云 RAM 用户的 AK（权限只需 `dysms:SendSms`） |
   | Signature Name | 短信签名，例如「专注网」 |
   | Templates | `[{"usageType":"SignIn","templateCode":"SMS_xxxx"},{"usageType":"Register","templateCode":"SMS_xxxx"}, ...]` |
   模板正文里要包含 `${code}` 占位符，例如：`您的验证码是 ${code}，5 分钟内有效。`
5. 进入 **Sign-in experience**，把「手机号验证码」设为登录/注册方式（可同时保留邮箱密码）。

## 各端接入

| 端 | 库 | 关键点 |
|---|---|---|
| Web (React) | `@logto/react` | `<LogtoProvider config={{ endpoint, appId }}>` + `useLogto().signIn(redirectUri)` |
| Android | AppAuth-Android / `Logto` 官方 SDK | Native 应用，PKCE，自定义 scheme 回调 |
| Windows 桌面 | 任意 OIDC 库（如 `oidc-client-ts`）| 系统浏览器 + `http://127.0.0.1:<port>/callback` 回环，PKCE |

所有应用共享同一个 `auth.focus.beer`，用户在一处登录，其余应用走 SSO 静默续期。

## 短信（阿里云号码认证服务 · 短信认证）

本账号用的是**号码认证服务（dypnsapi）的 `SendSmsVerifyCode`**，不是短信服务（dysmsapi）：
后者个人账号要先过「资质」审核 + 申请签名模板，前者用**系统赠送签名 `恒创联众` + 赠送模板 `100001`** 即可发。

但 Logto 内置的「阿里云短信」连接器只支持 dysmsapi，所以加了一个中转：

```
Logto（Connector: SMS → HTTP）──POST /send──► sms-bridge ──SendSmsVerifyCode──► 阿里云
                                              (python:3.12-alpine, 内网, 96MB 上限)
```

- 代码：`bridge/sms_bridge.py`，由流水线随 compose 一起上传（`extra_files` 输入）并挂载进容器
- Logto 连接器配置（控制台 → Connectors → SMS → HTTP）：
  | 字段 | 值 |
  |---|---|
  | Endpoint | `http://sms-bridge:8080/send` |
  | Authorization | `Bearer <服务器 .env 里的 BRIDGE_TOKEN>` |
- bridge 环境变量：`ALIYUN_AK_ID` / `ALIYUN_AK_SECRET` / `ALIYUN_SMS_SIGN` / `ALIYUN_SMS_TEMPLATE` / `BRIDGE_TOKEN`，全部来自 `.env`
- 自检：`curl http://172.20.0.4:8080/healthz`（容器 IP 会变，用 `docker inspect sms-bridge` 查）
- **注意**：验证码的生成/校验由 Logto 负责，bridge 只是把 Logto 给的 code 透传给阿里云（`TemplateParam={"code":...,"min":"5"}`）

## 运维

```bash
ssh deploy@47.102.218.59
cd /srv/stack/focus-auth
docker compose -p focus-auth ps
docker compose -p focus-auth logs -f logto
docker compose -p focus-auth logs -f logto-postgres
```

- 数据在 docker volume `focus-auth_logto-pg-data`，**删容器不会删数据，但 `docker compose down -v` 会**
- 备份：`docker exec logto-postgres pg_dump -U logto logto | gzip > logto-$(date +%F).sql.gz`

## 注意

- 管理台必须先过 basic auth 再能访问，否则任何人都可能抢先注册成管理员。上线后确认一次。
- Logto 的短信连接器把 AK 存在自己的数据库里（加密字段），不落仓库。
