# 燃动 FitCoach

AI 健身教练 + 社区 + 私信 + 场地预约的 Web 应用。

- 用户建立健身项目，与 AI 对话生成周训练计划，按动作打卡。
- 可以发布公开周计划、复制别人的计划，发图文动态、关注他人、私信聊天。
- 通过高德 JS API 搜索附近健身房和公园，并预约到店时间。

## 1. 功能

**训练**

- AI 对话：按项目隔离对话记忆，支持 SSE 流式输出。
- 两阶段 RAG：ChromaDB 向量召回 + LLM 重排，取前 4 条作为回答依据。
- 周训练计划：一周 7 天训练/休息安排、动作组数次数、严格 JSON 校验，失败自动重试。
- 动作库：37 个受控动作名，覆盖步骤、要点、常见错误，前端可查看「怎么做」。
- 打卡：按动作打卡/取消，首页与「我的」页同步本周完成数。

**方案广场**

- 发布/下架自己的周计划，填写标题和简介。
- 浏览公开计划，查看作者、动作数和已复制次数。
- 免费复制为副本到自己的项目，不修改原作者计划。

**社区**

- 图文动态：最多 9 张图，支持删除自己的动态。
- 点赞与评论：点赞幂等，评论支持一层回复（回复 @昵称）。
- 个人主页：昵称、头像、简介、动态数、获赞数，本人可编辑资料和 10 位数字 ID。

**私信**

- 关注/粉丝列表，关注与取关幂等。
- 会话列表与聊天页，支持历史分页和增量拉取。
- 搜索找人：按昵称或用户名（含 10 位数字 ID）搜到任意用户，直接开始对话，不要求互相关注。
- 3 秒轮询新消息，切后台暂停，回到页面立即补拉。
- 未读提醒：会话未读角标、底部「消息」Tab 红点（30 秒刷新）。

**场地与预约**

- 高德周边检索：定位失败回落默认坐标，搜 5 公里内健身房/公园。
- 地图：列表页显示当前位置，详情页显示场馆标记。
- 预约：选择时间（至少提前 30 分钟）、填写备注，同馆同天只允许一条待使用预约。
- 我的预约：待使用/已使用/已取消状态，待使用可取消。

**管理后台**

- `/admin` 桌面布局，不套手机画框；仅管理员可进。
- 数据看板：用户、动态、方案、预约、评论、私信总量与今日新增。
- 用户管理：按用户名/昵称搜索，禁用/解禁账号；动态管理：删除动态。
- 方案管理：查看已公开计划并下架；评论管理：全站评论列表，可删除单条（删根评论时其回复降级为普通评论）。
- 模型成本：按场景（chat / plan / rerank / welcome）聚合调用次数、token 与平均耗时，附最近 20 条明细，不做金额换算。
- 写操作记录到 `admin_log`（暂无可视化日志页）。

## 2. 架构

```mermaid
flowchart LR
    B[浏览器<br/>用户端 + 管理后台] --> N[nginx<br/>frontend:8081]
    N -->|/api| F[FastAPI<br/>backend:8001]
    F --> M[(MySQL 8<br/>3308)]
    F --> C[(ChromaDB<br/>知识库)]
    F --> L[LLM API<br/>OpenAI 兼容]
    B --> A[高德 JS API]
```

## 3. 技术栈

| 层 | 技术 |
| --- | --- |
| 前端 | Vue 3、Vite、Vue Router、Pinia、Axios |
| 后端 | FastAPI、SQLAlchemy 2.x、Pydantic v2、PyMySQL |
| 数据库 | MySQL 8（utf8mb4） |
| 向量库 | ChromaDB |
| 鉴权 | bcrypt 密码哈希、JWT Bearer |
| 大模型 | OpenAI 兼容 Chat Completions / Embeddings 接口 |
| 地图 | 高德 JS API 2.0（PlaceSearch、Geolocation） |
| 部署 | Docker Compose、Nginx、GitHub Actions |

## 4. 演示账号与登录

| 用户名 | 密码 | 说明 |
| --- | --- | --- |
| `demo` | `FitDemo2026!` | 唯一管理员 |
| `kai` | `FitDemo2026!` | 普通用户 |
| `lin` | `FitDemo2026!` | 普通用户 |

支持两种登录方式：

- 用户名 + 密码。
- 手机号 + 验证码：演示环境不接短信服务商，验证码直接显示在页面上。

`demo` 登录后可从「我的 → 管理后台」进入 `/admin`。普通用户访问后台接口返回 403，访问 `/admin` 会被路由守卫送回首页。

## 5. 快速开始

前置：Docker；Windows 需要 WSL2。

```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

按下表填写变量，不要把真实值提交到 Git。

| 变量 | 文件 | 说明 |
| --- | --- | --- |
| `MYSQL_ROOT_PASSWORD` | 根 `.env` | MySQL root 密码 |
| `MYSQL_PASSWORD` | 根 `.env` | 业务数据库用户密码，用户名默认 `fitness` |
| `LLM_API_KEY` | `backend/.env` | 大模型接口密钥 |
| `LLM_BASE_URL` | `backend/.env` | OpenAI 兼容接口根地址 |
| `LLM_MODEL` | `backend/.env` | 对话模型名 |
| `VITE_AMAP_KEY` | 根 `.env` | 高德 Web 端（JS API）Key |
| `VITE_AMAP_SECURITY` | 根 `.env` | 高德 JS API 安全密钥 |

`backend/.env` 的 `JWT_SECRET` 建议改成随机长字符串。高德变量在构建前端镜像时读取，修改后需要重新构建 `frontend`。

```bash
docker compose up -d --build
```

打开 <http://localhost:8081>。首次启动会自动建表并导入演示数据。

| 服务 | 端口 |
| --- | --- |
| 前端 nginx | 8081 |
| 后端 API / 文档 | 8001 / <http://localhost:8001/docs> |
| MySQL | 3308 |

## 6. 目录结构

```text
fitness-platform/
├── backend/
│   ├── app/            # FastAPI 入口、routers、services、models、动作库
│   ├── tests/          # pytest（130 条）
│   └── Dockerfile
├── frontend/
│   ├── src/            # Vue 页面、组件、路由、接口、store、utils
│   ├── nginx.conf
│   └── Dockerfile
├── sql/                # init.sql、seed_demo.sql、migrations
├── docs/               # 答辩材料（不进 Git）
├── docker-compose.yml
└── .github/workflows/  # GitHub Actions
```

## 7. 测试与 CI

后端使用 pytest，当前 **130 条**：

```bash
cd backend
pytest tests -q
```

Windows 虚拟环境：

```bash
cd backend
./.venv/Scripts/python.exe -m pytest tests -q
```

GitHub Actions 包含三个 job：

- Frontend build：安装依赖并执行 `npm run build`。
- Backend checks：跑 pytest、编译检查、导入检查。
- Docker images：构建后端与前端镜像并推送到 GHCR。

## 8. 已知限制

- 私信用 3 秒轮询，不是 WebSocket。
- 不接真实短信和第三方登录；手机号验证码是演示码。
- 不接真实支付。
- 每次只生成 1 周（7 天）训练计划，不是 8 周或 12 周全量生成。
- 连续打卡天数只能根据当前周计划的完成动作回溯，跨周不连续。
- 高德周边检索不返回营业时间，详情页统一显示「暂无营业时间」。
- 后台操作日志只写入 `admin_log`，没有日志查看页面。
- 动作库只做文字说明，没有动作配图。
