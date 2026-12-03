# 燃动 FitCoach · AI 私人健身教练

前后端分离的健身 Web 原型：用户注册登录后，可创建多个健身项目；每个项目拥有独立档案、独立 `system_prompt` 与独立对话记忆。AI 对话链路为 **RAG 健身知识库检索 + 外部大模型**，用于生成个性化训练计划、饮食方案与安全注意事项。

> 本项目为原型演示，AI 生成内容仅供参考，不能替代医生、专业营养师；身体出现刺痛请立即停止训练。

---

## 1. 功能范围

- 用户注册、登录、JWT Token 鉴权
- 一个用户创建多个健身项目
- 项目增删改查（创建 / 修改时自动重新拼接 `system_prompt`）
- 删除项目级联删除该项目全部对话记录
- 新建项目自动调用 LLM 生成欢迎语并写入对话记录（失败时写入兜底文案）
- RAG 检索公共健身知识库，拼接进 LLM 上下文
- AI 对话页、快捷生成训练/饮食/安全注意事项按钮
- 全接口统一返回 `{code, msg, data}`

**明确不做**：打卡、数据图表、社区、视频、商城、硬件设备、食物拍照识别。

---

## 2. 技术栈

| 层 | 技术 |
| --- | --- |
| 前端 | Vue 3 + Vite + Vue Router + Pinia + Axios + marked + DOMPurify |
| 后端 | FastAPI + SQLAlchemy 2.x + PyMySQL + Pydantic v2 |
| 数据库 | MySQL 8.0（utf8mb4） |
| 向量库 | Chroma（持久化目录 / Docker Volume） |
| 鉴权 | bcrypt 密码哈希 + python-jose JWT |
| 大模型 | 任意 OpenAI 兼容 Chat Completions 接口（地址/密钥/模型全部在 `.env`） |
| Embedding | 任意 OpenAI 兼容 `/embeddings` 接口（地址/密钥/模型全部在 `.env`） |
| 部署 | Docker / Docker Compose / Nginx + GitHub Actions CI |

业务大模型与 Embedding 服务均由你后续自行在 `backend/.env` 中配置，源码中不存在任何密钥或写死的模型服务地址。

---

## 3. 目录结构

```text
fitness-platform/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI 入口、异常处理、启动初始化
│   │   ├── config.py               # .env 配置
│   │   ├── database.py             # SQLAlchemy 引擎 / Session
│   │   ├── models.py               # user / fitness_project / chat_history
│   │   ├── schemas.py              # 请求参数校验
│   │   ├── security.py             # bcrypt + JWT
│   │   ├── deps.py                 # Bearer Token 鉴权依赖
│   │   ├── response.py / errors.py / utils.py
│   │   ├── routers/                # user / fitness_project / chat
│   │   ├── services/
│   │   │   ├── prompt_builder.py   # system_prompt 模板拼接
│   │   │   ├── llm_client.py       # OpenAI 兼容 Chat 调用
│   │   │   ├── rag.py              # Chroma 入库 / 检索 / 切分
│   │   │   ├── chat_service.py     # 聊天链路与欢迎语
│   │   │   └── project_service.py  # 项目归属校验
│   │   └── knowledge/              # 示例公共健身知识库（RAG 种子数据）
│   ├── scripts/init_rag.py         # 知识库初始化 / 重建
│   ├── requirements.txt
│   ├── .env.example
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/                    # Axios 封装与接口
│   │   ├── components/             # 登录布局、项目表单弹窗、确认框、Toast
│   │   ├── composables/            # Toast
│   │   ├── router/                 # 路由与登录守卫
│   │   ├── stores/                 # Pinia 登录态
│   │   ├── styles/main.css
│   │   └── views/                  # 登录 / 注册 / 项目列表 / AI 对话
│   ├── nginx.conf
│   ├── package.json
│   └── Dockerfile
├── sql/init.sql                    # MySQL 建库建表脚本
├── docker-compose.yml
├── .env.example                    # Compose 用变量
└── .github/workflows/ci.yml        # CI：后端检查 + 前端构建 + Docker 镜像
```

---

## 4. 快速开始

### 4.1 Docker Compose 一键启动（推荐）

前置：Docker Desktop / Docker Engine + Compose v2。

```bash
# 1. 准备环境变量
cp backend/.env.example backend/.env
cp .env.example .env

# 2. 编辑 backend/.env
#    至少填写 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL
#    以及 EMBEDDING_BASE_URL / EMBEDDING_API_KEY / EMBEDDING_MODEL
#    并修改 JWT_SECRET

# 3. 启动
docker compose up --build -d

# 4. 查看状态与日志
docker compose ps
docker compose logs -f backend
```

访问（端口由根目录 `.env` 的 `FRONTEND_PORT` / `BACKEND_PORT` 决定，默认 8080 / 8000）：

- 前端：<http://localhost:8080>
- 后端 API 文档：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/api/health>

后端启动时会自动建表（数据库已存在时）；若已配置 Embedding，还会自动把 `app/knowledge/*.md` 写入 Chroma。已有数据时不会重复写入。

手动重建知识库：

```bash
# 追加新知识后入库（集合为空才写入）
docker compose exec backend python -m scripts.init_rag

# 清空并重建（更换 Embedding 模型后必须执行）
docker compose exec backend python -m scripts.init_rag --reset
```

> `sql/init.sql` 只在 MySQL 数据卷首次创建时执行。修改表结构后需自行迁移或删除卷重建（会丢数据）。
>
> 端口冲突时修改根目录 `.env` 中的 `BACKEND_PORT` / `FRONTEND_PORT` / `MYSQL_PORT`。
>
> 国内网络构建提示：后端 Dockerfile 默认使用清华 PyPI 源（`PIP_INDEX_URL`），前端默认使用 npmmirror（`NPM_REGISTRY`），均可用 `--build-arg` 覆盖；Docker Hub 拉取慢时请配置镜像加速器。

### 4.2 本地开发

前置：Python 3.11–3.13（Docker / CI 使用 3.11）、Node.js 20+（Docker 使用 20）、MySQL 5.7.26 及以上（utf8mb4）。

```bash
# 1. 初始化数据库
mysql -u root -p < sql/init.sql

# 2. 后端
cd backend
python -m venv .venv

# Windows Git Bash
source .venv/Scripts/activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# 编辑 .env：DATABASE_URL、JWT_SECRET、LLM_*、EMBEDDING_*

python -m scripts.init_rag
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

```bash
# 3. 前端（新终端）
cd frontend
npm install
npm run dev
```

访问 <http://localhost:5173>。Vite 已配置 `/api` 代理到 `http://localhost:8000`，可通过 `VITE_DEV_API_TARGET` 修改。

### 4.3 快速验证

1. 打开前端 → 注册 → 登录
2. 创建项目（带身高、体重、伤病、器械、忌口等档案）
3. 创建成功后自动跳转对话页，能看到 AI 欢迎语
4. 点击「生成一周训练计划」或输入问题，确认 AI 回复带安全提示
5. 返回列表编辑 / 删除项目，确认删除后对话记录一并删除

### 4.4 已验证的运行环境（本机实测）

| 场景 | 数据库 | 后端 | 前端 | 说明 |
| --- | --- | --- | --- | --- |
| 本地开发 | phpStudy MySQL 5.7.26 @ `127.0.0.1:3307` | uvicorn @ `127.0.0.1:8001` | Vite @ `127.0.0.1:5173` | 8000/8080 被其他项目占用，故改用 8001/5173，Vite 用 `VITE_DEV_API_TARGET` 指向 8001 |
| Docker Compose | 容器 mysql:8.0 @ 宿主 `3308` | 容器 @ 宿主 `8001` | Nginx @ 宿主 `8081` | 三容器均 healthy，Chroma 与 MySQL 数据卷重启后仍保留 |

实测通过的链路：注册/登录、JWT 鉴权、项目增删改查、改档案后 system_prompt 重写、新建项目欢迎语、编辑不重复欢迎语、RAG 检索 + 真实大模型对话、回复带免责声明、跨用户 404、未登录 401、删除项目级联删对话、容器重启后向量库 11 片段不丢失。

---

## 5. 环境变量（backend/.env）

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | 是 | MySQL 连接串，需带 `?charset=utf8mb4` |
| `JWT_SECRET` | 是 | JWT 签名密钥，上线必须改为随机长字符串 |
| `JWT_EXPIRE_MINUTES` | 否 | Token 有效期，默认 10080 分钟（7 天） |
| `LLM_BASE_URL` | 是 | OpenAI 兼容接口根地址，如 `https://api.xxx.com/v1` |
| `LLM_API_KEY` | 是 | 业务大模型密钥 |
| `LLM_MODEL` | 是 | 对话模型名 |
| `LLM_TEMPERATURE` | 否 | 默认 0.7 |
| `LLM_MAX_TOKENS` | 否 | 0 表示不传该参数 |
| `LLM_TIMEOUT` | 否 | 默认 90 秒 |
| `EMBEDDING_BASE_URL` | RAG 必填 | Embedding 服务根地址；留空则回退 `LLM_BASE_URL` |
| `EMBEDDING_API_KEY` | RAG 必填 | 留空则回退 `LLM_API_KEY` |
| `EMBEDDING_MODEL` | RAG 必填 | Embedding 模型名 |
| `CHROMA_PERSIST_DIR` | 否 | Chroma 持久化目录，默认 `./data/chroma` |
| `CHROMA_COLLECTION` | 否 | 集合名，默认 `fitness_knowledge` |
| `RAG_TOP_K` | 否 | 每次检索片段数，默认 4 |
| `RAG_AUTO_SEED` | 否 | 启动时自动灌入知识库，默认 `true` |
| `CORS_ORIGINS` | 否 | 允许跨域前端地址，逗号分隔 |

根目录 `.env` 仅给 Docker Compose 使用（MySQL 密码、映射端口）。**LLM / Embedding / JWT 密钥统一放 `backend/.env`，不要提交到 Git。**

---

## 6. 数据库

初始化脚本：[sql/init.sql](sql/init.sql)

| 表 | 说明 |
| --- | --- |
| `user` | 用户，密码为 bcrypt 哈希 |
| `fitness_project` | 健身项目，含完整档案与自动生成的 `system_prompt` |
| `chat_history` | 对话记录，`project_id` 外键级联删除 |

- 向量库为独立 Chroma，只存放公共健身知识，不写用户业务数据。
- 删除项目时，后端显式删除该 `project_id` 下全部 `chat_history`，同时数据库外键也配置了 `ON DELETE CASCADE`。

---

## 7. RAG 知识库

- 种子文档：`backend/app/knowledge/fitness_knowledge.md`（训练原则、增肌、减脂、动作标准、饮食、伤病禁忌、恢复与安全红线等）
- 切分：按 Markdown 标题分节，单片段约 480 字符
- 入库：通过 `.env` 中的 OpenAI 兼容 Embedding 接口生成向量，写入 Chroma
- 检索：`/api/chat/send` 用用户问题检索 Top K 片段，作为参考资料拼接进 LLM 用户消息
- 用户业务数据不会写入向量库
- 百炼 `text-embedding-v3` 单次请求最多 10 条文本，`rag.py` 的 `BATCH_SIZE` 已设为 10；换用其他 Embedding 服务时可自行调大

**更换 Embedding 模型后必须重建集合**（向量维度会变化）：

```bash
python -m scripts.init_rag --reset
# Docker:
docker compose exec backend python -m scripts.init_rag --reset
docker compose restart backend   # 让运行中的服务重新加载集合句柄
```

> 建议在服务启动前完成初始化；若服务已运行，执行 `--reset` 后请重启后端。

---

## 8. 接口文档

统一返回：

```json
{ "code": 200, "msg": "查询成功", "data": null }
```

错误码：`200` 成功、`400` 参数错误、`401` 未登录/Token 失效、`404` 资源不存在、`500` 服务内部异常。

需要登录的请求头：`Authorization: Bearer {token}`

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/user/register` | 否 | 注册 |
| POST | `/api/user/login` | 否 | 登录，返回 token |
| GET | `/api/fitness-project/list` | 是 | 项目列表 |
| POST | `/api/fitness-project/create` | 是 | 创建项目（自动生成 prompt + 欢迎语） |
| GET | `/api/fitness-project/{project_id}` | 是 | 项目详情（含 system_prompt） |
| PUT | `/api/fitness-project/{project_id}` | 是 | 修改项目（重新生成 prompt） |
| DELETE | `/api/fitness-project/{project_id}` | 是 | 删除项目 + 级联删除对话 |
| GET | `/api/chat/history?project_id=xxx` | 是 | 对话历史 |
| POST | `/api/chat/send` | 是 | RAG + LLM 发送消息（可选 `stream` 流式） |
| GET | `/api/health` | 否 | 健康检查 |

完整交互式文档：启动后访问 `/docs`（Swagger UI）。

### 聊天链路（`POST /api/chat/send`）

严格按以下顺序执行：

1. 校验项目归属，读取该项目 `system_prompt`
2. 读取该项目全部历史对话（原型阶段不截断）
3. 用用户新消息做 RAG 检索
4. 组装：system prompt + 历史对话 + RAG 片段 + 新消息，调用 LLM
5. LLM 成功后，将用户消息与 AI 回复一起写入 `chat_history`
6. 返回 `{ai_content}`

不同 `project_id` 的上下文完全隔离。

### 流式输出（`stream` 可选）

`POST /api/chat/send` 的请求体增加可选字段 `stream`，默认 `false`：

```json
{ "project_id": 1, "user_message": "帮我制定训练计划", "stream": true }
```

- `stream` 缺省或为 `false`：保持原有响应 `{code,msg,data:{ai_content}}`。
- `stream=true`：HTTP 200，响应类型为 `text/event-stream`，并带 `Cache-Control: no-cache`、`Connection: keep-alive`、`X-Accel-Buffering: no`。
- 帧格式（每帧以空行结束）：

```text
data: {"type":"delta","content":"增量文本"}

data: {"type":"done","ai_content":"完整文本（含免责声明）"}

data: {"type":"error","code":500,"msg":"错误描述"}
```

- `delta` 只包含正文增量；`done.ai_content` 与数据库保存的 assistant 内容一致。
- 开始流之前的鉴权、参数、归属、RAG、LLM 配置错误仍返回普通 `{code,msg,data}` JSON；流中错误以 `error` 帧返回。
- 流式成功才落库；失败或客户端中止不会写入 user/assistant 记录。
- 免责声明由后端保证存在且完整，位置可能在正文中而非末尾；不会为移动到末尾而重复追加。

---

## 9. CI/CD 与部署

已提供 [.github/workflows/ci.yml](.github/workflows/ci.yml)：

- 后端：Python 3.11 安装依赖、编译检查、导入检查
- 前端：Node 20 安装依赖并执行生产构建
- Docker：构建前后端镜像

上线建议：

1. 修改 `JWT_SECRET`，确认 `backend/.env` 未提交 Git
2. 使用 Nginx / 云负载均衡终止 TLS，反向代理到前端 80 或后端 8000
3. 为 MySQL 与 Chroma 使用持久化卷，定期备份 MySQL
4. 在 CI 中增加镜像推送（GHCR / 私有 Registry）与服务器拉取部署步骤
5. 生产环境设置 `APP_ENV=production`，按需关闭 `/docs` 或加访问控制

前后端启动命令：

```bash
# 前端生产构建
cd frontend && npm install && npm run build

# 后端生产启动（Chroma PersistentClient 为单进程模式，保持 1 个 worker）
cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

> 如需多 worker / 多实例，请将 Chroma 切换为独立服务端模式，并避免并发初始化知识库。

---

## 10. 常见问题

**大模型调用失败（500）**
检查 `backend/.env` 的 `LLM_BASE_URL` 是否包含 `/v1`、`LLM_API_KEY`、`LLM_MODEL`；查看后端日志中的 HTTP 状态与响应片段。修改 `.env` 后需重启服务。

**RAG 检索失败（500）**
检查 `EMBEDDING_BASE_URL` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL` 是否支持 `/embeddings`；执行 `python -m scripts.init_rag` 灌入知识库。更换模型后执行 `--reset`。

**知识库总是为空 / 检索不到**
确认 `RAG_AUTO_SEED=true` 或手动执行初始化；确认 Chroma 目录可写（Docker 中为 `/app/data/chroma` 卷）。

**401 且前端跳回登录页**
Token 过期或 `JWT_SECRET` 变更，重新登录即可。

**MySQL 连接失败**
本地确认已执行 `sql/init.sql` 且 `DATABASE_URL` 正确；Docker 中确认 `mysql` 健康、`backend/.env` 已存在（Compose 需要该文件）。

**跨域错误**
把前端实际地址加入 `CORS_ORIGINS`，或使用 Docker 中 Nginx 的同源 `/api` 代理。

---

## 11. 安全与免责

- 禁止把任何真实密钥、数据库密码写入源码或提交 Git；仅通过 `.env` 注入。
- 本项目定位为原型演示，未包含邮箱验证、找回密码、限流、审计等生产能力，正式上线前需补充。
- AI 生成的训练、饮食与安全建议仅供参考，不能替代医生或专业营养师；出现刺痛、胸闷、眩晕等情况请立即停止训练并就医。
