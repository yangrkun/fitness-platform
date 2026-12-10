# 燃动 FitCoach

AI 健身教练 + 社区 + 私信 + 附近场馆预约的 Web 应用。

- 用户建立健身项目，与 AI 对话生成一周训练计划，按动作打卡。
- 可以发布或复制训练方案，发图文动态、关注他人、私信聊天。
- 通过高德 JS API 搜索附近健身房和公园，并预约到店时间。

## 1. 功能

**训练**

- AI 对话：按项目隔离对话记忆，支持 SSE 流式输出。
- 两阶段 RAG：先用 ChromaDB 向量召回，再让 LLM 重排，取前 4 条作为回答依据。
- 结构化周计划：7 天训练/休息安排、动作组数次数、严格 JSON 校验，失败自动重试。
- 动作库：37 个受控动作名，覆盖步骤、要点、常见错误，前端可查看「怎么做」。
- 打卡：按动作打卡/取消，首页与计划页同步今日与本周进度。

**社区**

- 图文动态：最多 9 张图，支持删除自己的动态。
- 点赞与评论：点赞幂等，计数与明细同事务更新。
- 个人主页：昵称、头像、简介、动态数、获赞数，本人可编辑资料。

**私信**

- 关注/粉丝列表，关注与取关幂等。
- 会话列表与聊天页，支持历史分页和增量拉取。
- 3 秒轮询新消息，切后台暂停，回到页面立即补拉。
- 未读红点：会话级未读数与「我的」页总未读数。

**方案市场**

- 发布训练方案：填写标题、简介、价格，也可下架。
- 市场列表与详情：展示作者、动作数、复制次数。
- 复制到自己的项目：生成本地副本，不修改原作者方案。

**场馆**

- 高德周边检索：定位失败回落默认坐标，搜 5 公里内健身房/公园。
- 地图：列表页显示当前位置，详情页显示场馆标记。
- 预约：选择时间（至少提前 30 分钟）、填写备注，同馆同天只允许一条待使用预约。
- 我的预约：待使用/已使用/已取消状态，待使用可取消。

## 2. 架构

```mermaid
flowchart LR
    B[浏览器<br/>Vue 3] --> N[nginx<br/>frontend:8081]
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

## 4. 快速开始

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

演示账号：

| 用户名 | 密码 |
| --- | --- |
| `demo` | `FitDemo2026!` |
| `kai` | `FitDemo2026!` |
| `lin` | `FitDemo2026!` |

## 5. 目录结构

```text
fitness-platform/
├── backend/
│   ├── app/            # FastAPI 入口、路由、模型、服务
│   ├── tests/          # pytest 接口与纯函数测试
│   └── Dockerfile
├── frontend/
│   ├── src/            # Vue 页面、组件、路由、接口
│   ├── nginx.conf
│   └── Dockerfile
├── sql/                # init.sql、seed_demo.sql、migrations
├── docs/               # 答辩材料（不进 Git）
├── docker-compose.yml
└── .github/workflows/  # GitHub Actions
```

## 6. 测试与 CI

后端使用 pytest，当前 **118 条**：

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

## 7. 已知限制

- 支付是死的：方案可以标价、有「解锁」按钮，点击只提示演示环境未接入支付。
- 短信是演示码：验证码直接显示在页面上，没有接真实短信服务商。
- 私信用 3 秒轮询，不是 WebSocket。
- 「12 周计划」目前只生成 1 周，名字是产品叫法，不是实际能力。
- 营业时间依赖高德详情接口，当前周边检索不返回该字段，统一显示「暂无营业时间」。
