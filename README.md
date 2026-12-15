<p align="center">
  <img src="https://raw.githubusercontent.com/zhaomaota97/focus-infra/main/docs/assets/banner-focus-auth.png" alt="focus-auth" width="100%" />
</p>

# focus-auth · 统一账号中心

<p align="center">
  <b>一套账号，登录 Focus 生态里的所有应用</b><br/>
  <sub>Logto 1.47 · OIDC / OAuth 2.1 · PKCE · 阿里云短信 · Docker Compose</sub>
</p>

<p align="center">
  <a href="https://github.com/zhaomaota97/focus-auth/actions/workflows/deploy.yml"><img alt="ci" src="https://github.com/zhaomaota97/focus-auth/actions/workflows/deploy.yml/badge.svg?branch=main" /></a>
  <a href="https://github.com/zhaomaota97/focus-auth/commits/main"><img alt="last commit" src="https://img.shields.io/github/last-commit/zhaomaota97/focus-auth?color=3da639" /></a>
  <img alt="stack" src="https://img.shields.io/badge/stack-Python%20%2B%20Logto-1f3a5f" />
  <img alt="license" src="https://img.shields.io/badge/license-MIT-3da639" />
  <img alt="deploy" src="https://img.shields.io/badge/deploy-compose-2496ed" />
  <a href="https://github.com/zhaomaota97/focus-infra/blob/main/docs/ECOSYSTEM.md"><img alt="ecosystem" src="https://img.shields.io/badge/eco-Focus%20Suite-6f42c1" /></a>
  <a href="https://github.com/zhaomaota97/focus-auth/stargazers"><img alt="stars" src="https://img.shields.io/github/stars/zhaomaota97/focus-auth?style=social" /></a>
</p>

> **本仓库是 [Focus 生态](https://github.com/zhaomaota97/focus-infra/blob/main/docs/ECOSYSTEM.md) 的一部分**：
> 统一账号（focus-auth）· 统一部署（focus-infra）· 统一分发（OSS + CDN）· 统一 AI 能力（focus-llm）。
>
> 📚 生态总览 → [ECOSYSTEM.md](https://github.com/zhaomaota97/focus-infra/blob/main/docs/ECOSYSTEM.md)

> **文档约定**：文中域名（`auth.example.com`、`admin.auth.example.com` …）均为占位符，
> 口令 / AccessKey 一律写成 `<...>`。真实值只存在于服务器 `/srv/stack/focus-auth/.env`（600），
> 不进仓库、不进 README、不进日志。

---

## ✨ 特性

- **一个账号登录全部应用**：Web / Android / Windows 共用同一套用户 ID（`sub`），SSO 静默续期。
- **OIDC + PKCE 公共客户端**：所有客户端都是 `SPA` / `Native` 类型，**没有 client_secret**，授权码走 S256。
- **手机号验证码登录**：Logto 负责生成与校验验证码，本仓库只负责把验证码变成一条短信。
- **阿里云号码认证短信**：走 `dypnsapi.SendSmsVerifyCode`（系统赠送签名 + 赠送模板 `100001`），
  绕开 `dysmsapi` 个人账号必须的「资质审核 + 自建签名 + 自建模板」。
- **自研短信桥**：`bridge/sms_bridge.py` 只用 Python 标准库（约 180 行），零第三方依赖，容器 96 MB 上限。
- **两个租户域**：`default`（用户登录）与 `admin`（控制台账号）各自独立的域名、API resource 与 M2M 应用，
  脚本按租户分别取管理令牌，互不串号。
- **M2M 管理令牌**：`client_credentials` + `scope=all` 拿 Management API 令牌，脚本化建应用、配连接器。
- **可复现初始化**：三个脚本覆盖「建应用 / 配连接器 / 配登录方式 / 自测短信」，可重复执行。
- **不压服务器**：三容器内存上限合计约 1.5 GB；镜像在 CI 侧拉齐，服务器不访问 Docker Hub。

## 🧭 生态位

整套系统长这样（本仓库用 **粗体** 标出）：

```mermaid
flowchart LR
    C["客户端<br/>App / Web / 桌面端"] --> T["Traefik<br/>focus-infra"]
    T --> S["<b>focus-auth</b><br/>Logto + 短信桥"]
    T --> U["focus-updates<br/>OTA 更新"]
    T --> L["focus-llm<br/>AI 网关"]
    T --> B["业务服务<br/>caixin / recall / 账账包"]
    S --> P[("logto-postgres<br/>logto-pg-data")]
    S -. 发短信 .-> Y["阿里云<br/>dypnsapi"]
    B -. 验签 JWT .-> S
    B --> D["focus-db<br/>共享 PostgreSQL"]
```

| 仓库 | 职责 | 与本仓库的关系 |
|---|---|---|
| [focus-auth](https://github.com/zhaomaota97/focus-auth) | 统一账号（Logto + 短信桥） | **本仓库**：签发 ID Token / Access Token |
| [focus-db](https://github.com/zhaomaota97/focus-db) | 共享 PostgreSQL | 无直接依赖：Logto 用自带的 `logto-postgres`，可改用共享实例 |
| [focus-infra](https://github.com/zhaomaota97/focus-infra) | Traefik 边缘 + 可复用部署流水线 | 本仓库由它的 `deploy-app.yml`（`type: compose`）部署，证书与路由由它的 Traefik 提供 |
| [focus-updates](https://github.com/zhaomaota97/focus-updates) | 自建 OTA 更新服务 | 无直接依赖：同为平台服务，OTA 不做登录鉴权 |
| [focus-llm](https://github.com/zhaomaota97/focus-llm) | 统一 LLM 网关 + 积分计费 | 它把本仓库的 `user_id` 当计费主体，但只读令牌里的 `sub`，不反查本服务 |
| [caixin-app](https://github.com/zhaomaota97/caixin-app) | 看财新 App 阅读器 | **依赖本仓库**：Native 客户端 + PKCE，验签本仓库签发的 JWT |
| [caixin-web](https://github.com/zhaomaota97/caixin-web) | 看财新 Web 阅读器 + API | **依赖本仓库**：SPA 公共客户端登录，后端用 JWKS 验签 |
| [recall-api](https://github.com/zhaomaota97/recall-api) | Recall 后端 | **依赖本仓库**：校验 JWT 后绑定用户数据 |
| [recall-web](https://github.com/zhaomaota97/recall-web) | Recall 网页端 | **依赖本仓库**：走 SSO 登录拿令牌 |
| [recall-app](https://github.com/zhaomaota97/recall-app) | Recall App | **依赖本仓库**：Native 客户端 + PKCE，与 caixin-app 走同一租户登录 |
| [voucherledger](https://github.com/zhaomaota97/voucherledger) | 账账包（代账工作台） | **依赖本仓库**：验签 JWT，注入用户上下文 |
| [focus-website](https://github.com/zhaomaota97/focus-website) | 官网 / 导航 / 下载页 | `focus-web` 应用的回调包含官网域名，登录后回跳 |

> 完整架构图、四条主线（账号 / 部署 / 分发 / AI）见 [ECOSYSTEM.md](https://github.com/zhaomaota97/focus-infra/blob/main/docs/ECOSYSTEM.md)。

## 🏗 架构

一个 `docker-compose.yml` 三个容器，两个对外域名：

```mermaid
flowchart TB
    subgraph Edge["Traefik（focus-infra，network: edge）"]
        R1["router logto<br/>Host auth.example.com"]
        R2["router logto-admin<br/>Host admin.auth.example.com"]
    end
    subgraph Stack["focus-auth（network: internal）"]
        L["logto<br/>svhd/logto:1.47.0<br/>:3001 用户 / :3002 控制台"]
        PG[("logto-postgres<br/>postgres:16-alpine")]
        SB["sms-bridge<br/>python:3.12-alpine :8080"]
    end
    U["浏览器 / App"] --> R1 --> L
    A["管理员"] --> R2 --> L
    L --> PG
    L -- "HTTP SMS 连接器 POST /send" --> SB
    SB -- "SendSmsVerifyCode" --> ALI["dypnsapi.aliyuncs.com"]
```

| 容器 | 镜像 | 端口 | 内存上限 | 网络 |
|---|---|---|---|---|
| `logto` | `svhd/logto:1.47.0` | 3001（用户）/ 3002（控制台） | 1024 MB | `internal` + `edge` |
| `logto-postgres` | `postgres:16-alpine` | 5432（仅内网） | 384 MB | `internal` |
| `sms-bridge` | `python:3.12-alpine` | 8080（仅内网） | 96 MB | `internal` |

启动方式与官方一致：**先迁移 + 初始化，再起服务** —
`entrypoint: ["sh", "-c", "npm run cli db seed -- --swe && npm start"]`。

## 🔐 登录时序（PKCE + 短信验证码）

```mermaid
sequenceDiagram
    autonumber
    participant C as 客户端（SPA / Native）
    participant T as Traefik
    participant L as Logto
    participant B as sms-bridge
    participant Y as 阿里云 dypnsapi
    participant API as 业务后端
    C->>C: 生成 code_verifier / code_challenge(S256)
    C->>T: GET /oidc/auth?response_type=code&code_challenge=...&prompt=consent
    T->>L: 转发
    L-->>C: 登录页
    C->>L: 提交手机号
    L->>B: POST /send {"to":"8613xxxxxxxxx","payload":{"code":"123456"}}
    B->>B: 归一化号码（去 86，取 11 位）
    B->>Y: SendSmsVerifyCode（HMAC-SHA1 签名）
    Y-->>B: {"Code":"OK","Success":true}
    B-->>L: 200 {"ok":true}
    C->>L: 提交验证码
    L-->>C: 302 redirect_uri?code=...
    C->>T: POST /oidc/token（code + code_verifier）
    L-->>C: id_token + access_token + refresh_token
    C->>API: Authorization: Bearer <access_token>
    API->>L: GET /oidc/jwks（缓存）
    API-->>C: 校验 iss/aud/exp 后返回数据
```

三个容易忽略的约束：① 必须带 `prompt=consent`，否则 Logto 不发 `refresh_token`；
② 手机号在库里统一是 `86` + 11 位，短信桥发送前剥掉 `86`（阿里云大陆号码不带国际区号）；
③ 公共客户端不能带 secret，否则被当成 `client_secret_basic` 并报
`client authentication must only be provided using one mechanism`。

## 🧱 技术栈

| 层 | 选型 | 说明 |
|---|---|---|
| 身份提供方 | Logto `1.47.0` | 开源 OIDC，自带管理台（:3002）与 Management API |
| 数据库 | PostgreSQL 16 alpine | 数据卷 `logto-pg-data`，只在 `internal` 网络 |
| 短信通道 | 阿里云 `dypnsapi` `SendSmsVerifyCode` | 号码认证服务，非 `dysmsapi` |
| 短信桥 | Python 3.12 + `http.server` | 无 pip 依赖，签名用 `hmac` + `hashlib` |
| 边缘 | Traefik（focus-infra） | Host 路由 + Let's Encrypt（`certresolver=le`） |
| 部署 | GitHub Actions → compose | 复用 `deploy-app.yml@v2` |

## 📁 目录结构

```text
focus-auth/
├─ docker-compose.yml             # logto + logto-postgres + sms-bridge
├─ bridge/sms_bridge.py           # 标准库短信桥：POST /send、GET /healthz
├─ scripts/
│  ├─ logto-create-apps.py        # 创建 focus-web / focus-android / focus-windows
│  ├─ logto-configure.py          # 配 HTTP SMS 连接器 + 登录体验（并回滚 admin 租户）
│  └─ test-aliyun-sms.py          # dysmsapi 发送自测，支持 --dry-run
└─ .github/workflows/deploy.yml   # 调用 focus-infra 可复用流水线（type: compose）
```

## 🚀 快速开始

### 1. 准备环境变量

```bash
git clone https://github.com/zhaomaota97/focus-auth.git && cd focus-auth
cat > .env <<'EOF'
LOGTO_PG_PASSWORD=<数据库强口令>
ALIYUN_AK_ID=<短信专用 AccessKey ID>
ALIYUN_AK_SECRET=<短信专用 AccessKey Secret>
ALIYUN_SMS_SIGN=恒创联众
ALIYUN_SMS_TEMPLATE=100001
BRIDGE_TOKEN=<openssl rand -hex 32>
EOF
chmod 600 .env
```

### 2. 起服务并初始化管理员

```bash
docker compose up -d && docker compose logs -f logto | head -40
```

首次启动依次执行：迁移 → 写入内置数据（`--swe`）→ 监听 3001/3002。
然后打开 `https://admin.auth.example.com`，**第一个注册的账号即超级管理员**。

### 3. 脚本化：建三个客户端应用

```bash
export LOGTO_M_DEFAULT_SECRET='<m-default 的 secret>'
python3 scripts/logto-create-apps.py
```

| 应用名 | 类型 | Redirect URI | 用途 |
|---|---|---|---|
| `focus-web` | `SPA` | `https://focus.example.com/callback`、`http://localhost:5173/callback` | 官网 + 各 Web 应用 |
| `focus-android` | `Native` | `io.focus.app:/callback` | Android（AppAuth + 自定义 scheme） |
| `focus-windows` | `Native` | `http://127.0.0.1:17890/callback` | Windows 桌面（系统浏览器 + 回环） |

### 4. 脚本化：配短信连接器 + 登录体验

```bash
export BRIDGE_TOKEN=$(grep BRIDGE_TOKEN .env | cut -d= -f2)
export LOGTO_M_ADMIN_SECRET='<m-admin 的 secret>'
python3 scripts/logto-configure.py
```

它依次做四件事：删掉 `default` 租户已有的 `Sms` 连接器；新建 `http-sms` 连接器
（`endpoint = http://sms-bridge:8080/send`，`authorization = Bearer <BRIDGE_TOKEN>`）；
把 `default` 登录体验改为「用户名密码 + 手机验证码」；把 `admin` 回滚成「仅用户名密码」。

### 5. 自测短信通道

```bash
export ALIYUN_AK_ID=... ALIYUN_AK_SECRET=... ALIYUN_SMS_SIGN=恒创联众 ALIYUN_SMS_TEMPLATE=100001
python3 scripts/test-aliyun-sms.py 13800138000 --dry-run   # 只打印签名与请求体，不花钱
python3 scripts/test-aliyun-sms.py 13800138000             # 真发一条（按条计费）
```

> 自测脚本走 `dysmsapi.SendSms`（验证 AK / 签名 / 模板资质），生产链路走
> `dypnsapi.SendSmsVerifyCode`。两者签名算法相同（RPC v1 + HMAC-SHA1），但**签名与模板不通用**。

## ⚙️ 环境变量

服务器 `/srv/stack/focus-auth/.env`（由 compose `env_file` 注入，**600 权限**）：

| 变量 | 必填 | 默认值 | 说明 |
|---|---|---|---|
| `LOGTO_PG_PASSWORD` | ✅ | — | `logto-postgres` 口令，同时拼进 Logto 的 `DB_URL` |
| `ALIYUN_AK_ID` | ✅ | — | 短信专用 RAM 用户 AK（最小权限） |
| `ALIYUN_AK_SECRET` | ✅ | — | 同上，Secret |
| `ALIYUN_SMS_SIGN` | ⬜ | `恒创联众` | 短信签名（dypnsapi 系统赠送签名） |
| `ALIYUN_SMS_TEMPLATE` | ⬜ | `100001` | 模板 Code（正文含 `${code}`） |
| `BRIDGE_TOKEN` | ✅ | 空 | 短信桥 Bearer 令牌；**为空则桥不再校验 Authorization** |
| `CODE_TTL_MINUTES` | ⬜ | `5` | 写进模板参数 `min`，仅用于文案展示 |

脚本侧另需（只在本机 export，不写进 `.env`）：`LOGTO_M_DEFAULT_SECRET`（`m-default` 的 secret）、
`LOGTO_M_ADMIN_SECRET`（`m-admin` 的 secret）、`BRIDGE_TOKEN`（须与 compose 一致）。

## 🔌 端点与接口

| 方法 | 路径 | 归属 | 说明 |
|---|---|---|---|
| GET | `/oidc/.well-known/openid-configuration` | Logto | 发现文档；`TRUST_PROXY_HEADER=1` 保证端点是 `https://` |
| GET | `/oidc/jwks` | Logto | 公钥集，业务后端验签用（**必须缓存**） |
| GET | `/oidc/auth` | Logto | 授权端点（PKCE） |
| POST | `/oidc/token` | Logto | 换令牌：授权码 / refresh / `client_credentials` |
| GET | `/oidc/me` | Logto | 用 Access Token 换用户信息 |
| GET | `/api/status` | Logto | 健康检查（部署流水线的 `health_path`） |
| GET/POST | `/api/*` | Logto Management API | 建应用、配连接器、改登录体验 |
| POST | `/send` | **sms-bridge** | `{"to","type","payload":{"code"}}` → 阿里云 |
| GET | `/healthz` | **sms-bridge** | 返回 `{"ok":true,"sign":...,"template":...}` |

```bash
# 用 M2M 令牌调管理 API
curl -s https://admin.auth.example.com/oidc/token \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d grant_type=client_credentials -d client_id=m-default \
  -d client_secret='<LOGTO_M_DEFAULT_SECRET>' \
  -d resource=https://default.logto.app/api -d scope=all

# 短信桥（成功 {"ok":true,"requestId":"..."}，失败 502 + aliyunCode/message）
curl -s http://sms-bridge:8080/send -H 'Authorization: Bearer <BRIDGE_TOKEN>' \
  -H 'Content-Type: application/json' \
  -d '{"to":"+8613800138000","type":"SignIn","payload":{"code":"123456"}}'
```

> `resource` 必须与租户对应：`default` → `https://default.logto.app/api`，
> `admin` → `https://admin.logto.app/api`。拿错 resource 会得到 403 `insufficient_scope`。

## 🔑 两个租户：default 与 admin

| 租户 | 对外域名 | Management API | M2M client | API resource | 登录方式 |
|---|---|---|---|---|---|
| `default` | `https://auth.example.com` | `/api` | `m-default` | `https://default.logto.app/api` | 用户名密码 + 手机验证码 |
| `admin` | `https://admin.auth.example.com` | `/api` | `m-admin` | `https://admin.logto.app/api` | 仅用户名密码 |

为什么分：控制台管理员和普通用户是两类身份，混在一个租户会出现「管理员手机号也能登 App」
「普通用户被引导到控制台域名」这类串号问题。

**管理台不要加 HTTP Basic Auth**：浏览器会把 `Authorization: Basic ...` 自动带到同源的 `/oidc/token`，
被 Logto 当成 `client_secret_basic`，报 `client_id mismatch` 或
`client authentication must only be provided using one mechanism`；在 Traefik 上剥掉该头又会连带剥掉
控制台自己的 `Bearer` 令牌（页面 Unauthorized）。要收紧就上 IP 白名单。

## 📨 短信桥（dypnsapi）

Logto 内置「阿里云短信」连接器只支持 `dysmsapi`，而个人账号在 `dysmsapi` 上必须过「资质 + 自建签名模板」；
号码认证服务 `dypnsapi` 可以直接用**系统赠送签名 + 赠送模板 `100001`**。所以用 Logto 的
「HTTP SMS 连接器」把请求转给自研桥（`bridge/sms_bridge.py`）：

| 点 | 实现 |
|---|---|
| 依赖 | 只用标准库（`http.server` / `hmac` / `hashlib` / `urllib`），`ThreadingHTTPServer` |
| 鉴权 | `BRIDGE_TOKEN` 非空时校验 `Authorization: Bearer <token>`，不匹配 401 |
| 号码归一化 | 只留数字；长度 > 11 且以 `86` 开头则剥掉 `86`；必须 11 位且以 `1` 开头，否则 400 |
| 模板参数 | `{"code":"<验证码>","min":"5"}`，`ensure_ascii=False` |
| 阿里云错误透传 | 非 OK 返回 **502** + `aliyunCode` / `message` / `requestId`，便于在 Logto 日志里定位 |
| 日志 | 打印 `phone_raw` / `normalized` / `aliyun_code` / `message` |
| 端点 | `POST /send`、`GET /healthz`；`PORT` 默认 8080 |

**验证码的生成与校验完全由 Logto 负责**，桥只把 Logto 给的 code 拼进模板参数透传出去。

## 📱 各端接入

| 端 | 推荐库 | 类型 | 关键点 |
|---|---|---|---|
| Web（React） | `@logto/react` | `SPA` | `<LogtoProvider config={{endpoint, appId}}>` + `useLogto().signIn(redirectUri)` |
| Android | AppAuth-Android / Logto 官方 SDK | `Native` | PKCE、自定义 scheme 回调、`prompt=consent` 拿 refresh token |
| Windows 桌面 | `oidc-client-ts` 等任意 OIDC 库 | `Native` | 系统浏览器 + `http://127.0.0.1:<port>/callback` 回环，PKCE |
| 后端 | JWKS 验签 | — | 只校验 `iss` / `aud` / `exp`，业务权限由各自访问控制层决定 |

```ts
import { LogtoProvider, useLogto, UserScope } from '@logto/react';

const config = { endpoint: 'https://auth.example.com', appId: '<focus-web id>', scopes: [UserScope.Phone] };

function LoginButton() {
  const { signIn, isAuthenticated } = useLogto();
  // prompt=consent 必须显式带上，否则拿不到 refresh_token
  return isAuthenticated ? <span>已登录</span>
    : <button onClick={() => signIn(`${location.origin}/callback`, { prompt: 'consent' })}>登录</button>;
}
```

## 🚢 部署

`.github/workflows/deploy.yml` 只声明参数，真正的流程在 focus-infra：

```yaml
jobs:
  deploy:
    uses: zhaomaota97/focus-infra/.github/workflows/deploy-app.yml@v2
    with:
      app: focus-auth
      domain: auth.example.com      # compose 模式下用于记录/健康检查
      type: compose
      compose_file: docker-compose.yml
      extra_files: bridge/sms_bridge.py
      health_path: /api/status
    secrets: inherit
```

`type: compose` 的语义：① CI 在 runner 上 `docker compose pull` 把镜像拉齐（**服务器不访问 Docker Hub**）；
② `docker save | ssh | docker load` 传到服务器；③ 服务器侧 `/srv/stack/focus-auth/.env` 提供变量，
`docker compose up -d --force-recreate`；④ 健康检查 `/api/status` 失败自动回滚。

```bash
cd /srv/stack/focus-auth
docker compose -p focus-auth ps
docker compose -p focus-auth logs -f logto
docker compose -p focus-auth logs -f sms-bridge
```

> 改完 `.env` 必须重跑一次 workflow 让容器重建生效（compose 模式已用 `--force-recreate`）。

## 🧯 排障 FAQ

<details>
<summary><b>客户端拿到的是 <code>http://</code> 端点，登录直接失败</b></summary>

Logto 在 Traefik 后面是明文 HTTP。v1.47 的变量名是 **`TRUST_PROXY_HEADER`**（旧版 `TRUST_PROXY` 已不生效），
不开它 Koa 不信任 `X-Forwarded-Proto`，发现文档里的 `authorization_endpoint` 会变成 `http://`。

```yaml
environment:
  TRUST_PROXY_HEADER: "1"
```

验证：`curl -s https://auth.example.com/oidc/.well-known/openid-configuration | jq .authorization_endpoint`
</details>

<details>
<summary><b>两个域名打到同一个容器，Traefik 报无法自动关联多个 Service</b></summary>

报错原文：`cannot be linked automatically with multiple Services`。一个容器暴露两个端口时，
必须给每个 router **显式指定 service**：

```yaml
- "traefik.http.routers.logto.service=logto"
- "traefik.http.services.logto.loadbalancer.server.port=3001"
- "traefik.http.routers.logto-admin.service=logto-admin"
- "traefik.http.services.logto-admin.loadbalancer.server.port=3002"
```
</details>

<details>
<summary><b>短信发不出去，Logto 日志只写 “Failed to send SMS”</b></summary>

按顺序查：① `curl http://<sms-bridge 容器 IP>:8080/healthz`，能通说明桥活着、签名/模板变量已读到；
② `docker compose logs sms-bridge` 里有阿里云原始 `Code`（如 `isv.SMS_TEMPLATE_ILLEGAL`）；
③ `BRIDGE_TOKEN` 两端不一致会直接 **401**；④ 号码不是 11 位或以 `1` 开头会返回 **400**。
</details>

## 🚧 边界与路线图

- 只接短信一种身份源，邮箱登录保留但未在生产启用。
- 管理台对公网开放，仅靠管理员口令；备份是手工 `pg_dump`，无定时任务（可复用 `focus-db` 策略）。
- 未实现设备数限制、邀请制、账号注销；手机号唯一性依赖库内标准化值，**不要手工改库**。

## 📄 许可

本仓库代码遵循 MIT。Logto 为 MPL-2.0，PostgreSQL 为 PostgreSQL License，阿里云 API 按服务条款使用。
仓库内**不包含**任何真实凭据：AccessKey、数据库口令、管理员密码均在服务器 `.env` 或管理员手中。

---

## 🔗 生态导航

<table>
  <tr>
    <td align="center" width="25%"><b>账号</b><br/><a href="https://github.com/zhaomaota97/focus-auth">focus-auth</a></td>
    <td align="center" width="25%"><b>数据</b><br/><a href="https://github.com/zhaomaota97/focus-db">focus-db</a></td>
    <td align="center" width="25%"><b>部署</b><br/><a href="https://github.com/zhaomaota97/focus-infra">focus-infra</a></td>
    <td align="center" width="25%"><b>OTA</b><br/><a href="https://github.com/zhaomaota97/focus-updates">focus-updates</a></td>
  </tr>
  <tr>
    <td align="center"><b>AI 网关</b><br/><a href="https://github.com/zhaomaota97/focus-llm">focus-llm</a></td>
    <td align="center"><b>阅读器 App</b><br/><a href="https://github.com/zhaomaota97/caixin-app">caixin-app</a></td>
    <td align="center"><b>阅读器 Web</b><br/><a href="https://github.com/zhaomaota97/caixin-web">caixin-web</a></td>
    <td align="center"><b>官网</b><br/><a href="https://github.com/zhaomaota97/focus-website">focus-website</a></td>
  </tr>
  <tr>
    <td align="center"><b>Recall API</b><br/><a href="https://github.com/zhaomaota97/recall-api">recall-api</a></td>
    <td align="center"><b>Recall Web</b><br/><a href="https://github.com/zhaomaota97/recall-web">recall-web</a></td>
    <td align="center"><b>Recall App</b><br/><a href="https://github.com/zhaomaota97/recall-app">recall-app</a></td>
    <td align="center"><b>账账包</b><br/><a href="https://github.com/zhaomaota97/voucherledger">voucherledger</a></td>
  </tr>
</table>

<p align="center"><sub>Focus Suite · 自托管 · 统一账号 · 统一部署</sub></p>
