# 燃动 FitCoach · AI 私人健身教练

前后端分离的健身 Web 原型：用户注册登录后可创建多个互相隔离的健身项目；每个项目有独立档案、自动生成的 `system_prompt`、独立对话历史、结构化周训练计划和打卡进度。P2 起增加了社区：个人主页、图文动态、点赞与评论。

AI 对话链路为 **RAG 健身知识库检索 + 外部 LLM**，并支持流式输出；计划生成使用严格 JSON 校验，首页提供“今日训练”和周历。

> 本项目为原型演示，AI 生成内容仅供参考，不能替代医生、专业营养师；身体出现刺痛请立即停止训练。

---

## 0. 架构总览

**部署形态**：前端 nginx 静态站点 → 后端 FastAPI → MySQL 落库 + Chroma 向量库检索 → 外部 LLM。开发用本地进程，演示用 docker compose 一键起三件套。

```mermaid
flowchart LR
    U[浏览器<br/>Vue3 + Vite] -->|HTTP / SSE| N[nginx<br/>静态资源 + /api 反代]
    N -->|/api| F[FastAPI<br/>:8001]
    F -->|SQLAlchemy 2.x| M[(MySQL 8<br/>12 张表)]
    F -->|向量召回 + LLM 重排| C[(Chroma<br/>健身知识库)]
    F -->|chat/completions<br/>embeddings| L[外部 LLM / 向量服务]
    F -. 镜像自动发布 .-> G[GHCR]
    GH[GitHub Actions] -->|三 job：前端构建 / 后端检查 / 镜像推送| G
```

**一次聊天请求的链路**（流式与非流式共用前半段，只在返回方式上分叉）：

```mermaid
sequenceDiagram
    participant U as 浏览器
    participant A as FastAPI
    participant R as Chroma
    participant L as LLM
    participant D as MySQL

    U->>A: POST /api/chat/send (stream=true)
    A->>D: 读项目 system_prompt + 该项目历史
    A->>A: 按 token 预算裁剪历史（最近 N 条必留）
    A->>R: 向量召回 top-10
    R-->>A: 候选证据
    A->>L: LLM 重排（失败回退向量顺序）
    L-->>A: 序号数组 → 取 top-4
    A->>L: 组装上下文后流式生成
    L-->>A: delta 增量
    A-->>U: SSE delta 帧（此时不写库）
    A->>D: 生成结束后短事务写入 user + assistant
    A-->>U: SSE done 帧（含引用与免责声明）
```

---

## 1. 功能范围

- 用户注册、登录、JWT Bearer 鉴权
- 一个用户创建多个健身项目
- 项目增删改查；创建 / 修改时自动重新拼接 `system_prompt`
- 新建项目自动调用 LLM 生成欢迎语（失败时写入兜底文案）
- 聊天链路严格按：读项目 `system_prompt` → 读该项目历史并按 token 预算裁剪 → RAG 证据检索 → 组装上下文 → LLM → 落库
- 非流式与 SSE 流式对话；回复包含免责声明
- RAG 证据透出：`source / snippet / score`，并持久化到 `chat_history.references_json`
- 结构化周训练计划：7 天、训练/休息日、动作清单、严格 JSON 校验、失败重试一次
- 同项目同周计划覆盖；有打卡时非 `force` 生成返回 409
- 动作打卡 / 取消打卡；日进度、周进度、完成率
- 首页“今日训练”大卡、当前自然周周历、项目切换和最近项目记忆
- 计划页支持 `?week_start=` 查看指定周计划
- 公共健身知识库 RAG；两阶段检索（向量召回 + LLM 重排，失败自动回退）；30 条离线评测集与报告
- 图形验证码与登录风控：注册恒要求验证码；登录**连续失败 3 次**后才要求（懒触发），120 秒过期、一次性使用
- 模型调用成本与耗时统计：每次调用落 `llm_call_log`，聊天页显示单条耗时/token 与今日累计
- 社区动态流：发图文（最多 9 张图）、点赞（幂等）、评论、删除自己的动态/评论
- 个人主页 `/u/:userId`：昵称、头像、简介、动态数、获赞数；本人可见本周打卡与项目数，可改资料
- 图片上传：本地磁盘 + `/api/uploads/` 静态访问，后端统一转 JPEG、长边 1600、单张 5MB

**明确不做**：数据图表、视频、商城、硬件设备、食物拍照识别。

---

## 2. 技术栈与目录

| 层 | 技术 |
| --- | --- |
| 前端 | Vue 3 + Vite + Vue Router + Pinia + Axios + marked + DOMPurify |
| 后端 | FastAPI + SQLAlchemy 2.x + PyMySQL + Pydantic v2 |
| 数据库 | MySQL 5.7.26+ / 8.0（utf8mb4） |
| 向量库 | Chroma 1.5.9（持久化目录 / Docker Volume） |
| 鉴权 | bcrypt 密码哈希 + python-jose JWT |
| 大模型 | OpenAI 兼容 Chat Completions 接口，全部配置在 `backend/.env` |
| Embedding | OpenAI 兼容 `/embeddings` 接口，全部配置在 `backend/.env` |
| 部署 | Docker / Docker Compose / Nginx + GitHub Actions |

```text
fitness-platform/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI 入口、异常处理、启动初始化
│   │   ├── config.py               # .env 配置
│   │   ├── database.py             # SQLAlchemy 引擎 / Session
│   │   ├── models.py               # 7 张业务表模型
│   │   ├── schemas.py              # 请求参数 / 计划结构校验
│   │   ├── security.py             # bcrypt + JWT
│   │   ├── deps.py                 # Bearer Token 鉴权
│   │   ├── routers/                # user / fitness_project / chat / plan / post / upload
│   │   ├── services/
│   │   │   ├── prompt_builder.py   # system_prompt 模板
│   │   │   ├── llm_client.py       # Chat / 流式 Chat 客户端
│   │   │   ├── rag.py              # Chroma 入库、检索、证据
│   │   │   ├── chat_service.py     # 聊天、历史清洗、免责声明
│   │   │   ├── plan_service.py     # 计划生成、校验、打卡、进度
│   │   │   ├── post_service.py     # 动态、点赞、评论
│   │   │   ├── profile_service.py  # 个人主页资料与统计
│   │   │   └── project_service.py  # 项目归属校验
│   │   └── knowledge/              # 公共健身知识库种子
│   ├── scripts/
│   │   ├── init_rag.py             # 知识库初始化 / 重建
│   │   └── eval_rag.py             # 30 条离线评测
│   ├── data/eval_report.md         # 评测报告（已纳入版本库）
│   ├── requirements.txt
│   ├── .env.example
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/                    # Axios 封装与接口
│   │   ├── components/             # 弹窗、Toast、布局
│   │   ├── router/                 # 路由与登录守卫
│   │   ├── stores/                 # Pinia 登录态
│   │   └── views/                  # 登录 / 项目列表 / PlanView / ChatView / 社区 / 动态详情 / 个人主页
│   ├── nginx.conf
│   ├── package.json
│   ├── package-lock.json
│   └── Dockerfile
├── sql/init.sql                    # 全量建库建表脚本
├── docker-compose.yml
├── .env.example                    # Compose 使用
└── .github/workflows/ci.yml
```

---

## 3. 运行

### 3.1 两套实际端口

| 场景 | MySQL | 后端 | 前端 |
| --- | --- | --- | --- |
| 本地开发 | `127.0.0.1:3307` | `127.0.0.1:8001` | `127.0.0.1:5173` |
| Docker Compose | 宿主机 `3308` | 宿主机 `8001` | 宿主机 `8081` |

Docker 端口由根目录 `.env` 的 `MYSQL_PORT / BACKEND_PORT / FRONTEND_PORT` 控制；当前 `.env.example` 已给出 `3308 / 8001 / 8081`。

### 3.2 Docker Compose

```bash
cp backend/.env.example backend/.env
cp .env.example .env

# backend/.env 至少配置：
# DATABASE_URL / JWT_SECRET / LLM_* / EMBEDDING_*

docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

访问：

- 前端：<http://localhost:8081>
- 后端 API 文档：<http://localhost:8001/docs>
- 健康检查：<http://localhost:8001/api/health>

**演示账号**：`demo / FitDemo2026!`。空库首次启动时，`docker-entrypoint-initdb.d` 会按顺序执行 `sql/init.sql`（建表）和 `sql/seed_demo.sql`（演示数据：demo 账号、两个项目、一周计划 7 天 20 个动作、4 条打卡、8 条历史对话；社区另有 `demo / kai / lin` 三个账号的主页、5 条动态、6 个赞、5 条评论，动态时间按导入时间往前推）。也就是说 `docker compose down -v` 之后重建，演示数据会自动回来，不需要手工造数据。脚本最后会把这份计划的 `week_start` 平移到**导入当天的自然周**（`raw_json` 里的快照一起替换），这样首页“今日训练”一定是有内容的四态、`本周 4/20` 的进度条可见，且“已有打卡再生成返回 409”这条链路随时能演示，不会因为跨周变成空态。

后端启动时会：

1. 连接数据库并执行 `Base.metadata.create_all`；
2. 在已存在的库中自动补建缺失的新表；
3. 若配置了 Embedding，自动确认 / 灌入 Chroma 知识库（已有数据不重复写入）。

### 3.3 本地开发

前置：Python 3.11–3.13、Node.js 20+、MySQL 5.7.26+（utf8mb4）。

```bash
# 1. 初始化数据库
mysql -u root -p < sql/init.sql

# 2. 后端
cd backend
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash
# source .venv/bin/activate          # macOS / Linux

pip install -r requirements.txt
cp .env.example .env
# 编辑 .env：
# DATABASE_URL=mysql+pymysql://root:你的密码@127.0.0.1:3307/fitness_db?charset=utf8mb4
# JWT_SECRET / LLM_* / EMBEDDING_*

python -m scripts.init_rag
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

```bash
# 3. 前端（新终端）
cd frontend
npm ci
VITE_DEV_API_TARGET=http://127.0.0.1:8001 npm run dev
```

访问 <http://localhost:5173>。Vite 的 `/api` 代理由 `VITE_DEV_API_TARGET` 指向后端。

### 3.4 环境变量（backend/.env）

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | 是 | MySQL 连接串，需带 `?charset=utf8mb4` |
| `JWT_SECRET` | 是 | JWT 签名密钥，上线必须改为随机长字符串 |
| `JWT_EXPIRE_MINUTES` | 否 | 默认 10080 分钟（7 天） |
| `LLM_BASE_URL` | 是 | OpenAI 兼容接口根地址 |
| `LLM_API_KEY` | 是 | 业务大模型密钥 |
| `LLM_MODEL` | 是 | 对话模型名 |
| `LLM_TEMPERATURE` | 否 | 默认 0.7 |
| `LLM_MAX_TOKENS` | 否 | 0 表示不传该参数 |
| `LLM_TIMEOUT` | 否 | 默认 90 秒 |
| `EMBEDDING_BASE_URL` | RAG 必填 | 留空回退 `LLM_BASE_URL` |
| `EMBEDDING_API_KEY` | RAG 必填 | 留空回退 `LLM_API_KEY` |
| `EMBEDDING_MODEL` | RAG 必填 | Embedding 模型名 |
| `CHROMA_PERSIST_DIR` | 否 | 默认 `./data/chroma` |
| `CHROMA_COLLECTION` | 否 | 默认 `fitness_knowledge` |
| `UPLOAD_DIR` | 否 | 动态图片目录，默认 `./data/uploads`；Docker 用 `/app/data/uploads` |
| `UPLOAD_MAX_MB` | 否 | 单张图片上限，默认 5MB |
| `UPLOAD_MAX_SIDE` | 否 | 压缩后长边像素，默认 1600 |
| `RAG_TOP_K` | 否 | 检索片段数，默认 4 |
| `RAG_RECALL_K` | 否 | 重排前的候选数，默认 10 |
| `RAG_RERANK_ENABLED` | 否 | 是否启用 LLM 重排，默认 `true` |
| `RAG_RERANK_MAX_CHARS` | 否 | 送进重排的每段候选字数上限，默认 200 |
| `RAG_AUTO_SEED` | 否 | 启动自动灌库，默认 `true` |
| `CONTEXT_MAX_TOKENS` | 否 | 单次请求历史上下文的 token 预算，默认 3000 |
| `CONTEXT_KEEP_RECENT` | 否 | 无条件保留的最近消息条数，默认 10 |
| `CORS_ORIGINS` | 否 | 逗号分隔 |

根目录 `.env` 仅供 Compose 使用；LLM / Embedding / JWT 密钥统一放 `backend/.env`，不要提交 Git。

### 3.5 现有库升级

- 新表 `training_plan / training_plan_day / training_plan_item / plan_checkin` 由后端启动时的 `create_all` 自动补建。
- 已有库的 `chat_history` 不会自动增加字段，必须手动执行：

```sql
ALTER TABLE chat_history ADD COLUMN references_json TEXT NULL;
```

- `sql/init.sql` 已包含该列和全部 12 张表，适用于全新数据库。
- P2 新增的 `user_profile / post / post_like / post_comment` 由后端启动时的 `create_all` 自动补建，已有库不用手工 ALTER；但**演示动态不会自动出现**（initdb 只跑一次），想在新功能下看到内容，可手工执行 `sql/seed_demo.sql` 里「社区演示数据」那一段，或直接自己发一条。
- 没有迁移框架；以后的字段变更仍需手动 SQL。

---

## 4. 数据库

初始化脚本：[sql/init.sql](sql/init.sql)

| 表 | 说明 |
| --- | --- |
| `user` | 用户 |
| `fitness_project` | 健身项目、档案、`system_prompt` |
| `chat_history` | 对话记录，含 `references_json` RAG 证据 |
| `training_plan` | 周计划，`UNIQUE(project_id, week_start)` |
| `training_plan_day` | 7 天计划日，`UNIQUE(plan_id, day_index)` |
| `training_plan_item` | 训练动作，挂 `day_id` |
| `plan_checkin` | 打卡，`UNIQUE(item_id)` |
| `user_profile` | 主页资料（昵称/头像/简介），`UNIQUE(user_id)` |
| `post` | 社区动态，含 `images_json`、`like_count`、`comment_count` |
| `post_like` | 点赞，`UNIQUE(post_id, user_id)` |
| `post_comment` | 评论 |
| `llm_call_log` | 每次模型调用的场景、token、耗时，用于成本统计 |

外键级联：

```text
user -> fitness_project -> chat_history
                       -> training_plan -> training_plan_day
                                        -> training_plan_item
                                        -> plan_checkin
     -> user_profile
     -> post -> post_like
             -> post_comment
```

- 删除项目会删除该项目的对话、计划、计划日和动作、打卡。
- 删除用户会级联删除名下所有项目及上述数据。
- `chat_history.references_json` 为 NULL 时，历史接口返回 `references: []`。
- Chroma 只保存公共健身知识，不写用户业务数据。
- 本地测试库路径：`backend/data/chroma`；Docker 使用 `chroma_data` volume。

---

## 5. RAG 与评测

### 5.1 知识库与检索

- 种子文档：`backend/app/knowledge/fitness_knowledge.md`
- 当前切分为 11 个片段，按 Markdown 二级标题组织
- 通过 `.env` 中的 OpenAI 兼容 Embedding 接口写入 Chroma
- 聊天使用 `retrieve_with_evidence()`，返回：

```json
{
  "source": "fitness_knowledge",
  "snippet": "原始知识片段",
  "score": 0.7046
}
```

- `score = round(1 / (1 + Chroma L2 distance), 4)`，范围 `(0, 1]`
- 计划生成仍使用原 `retrieve()`，返回纯文本片段
- 对话响应的 references 会写入 `chat_history.references_json`；计划生成不使用聊天历史

**两阶段检索（召回 + 重排）**：

```text
用户问题 ──▶ 向量召回 top-10（RAG_RECALL_K）
          ──▶ LLM 判断候选相关性，输出编号顺序
          ──▶ 取前 4 条（RAG_TOP_K）作为证据
```

- `score` 始终是向量相似度，重排只改变顺序，不改变证据口径
- 重排失败（模型超时、返回为空、编号无法解析）自动回退向量顺序，不影响对话
- 推理模型会把思维链 token 计入 `max_tokens`，所以第一次尝试给足预算；
  若仍失败，第二次关闭推理（`reasoning_effort: none`）重试，兼顾质量与稳定性
- 重排多一次外部调用，可用 `RAG_RERANK_ENABLED=false` 关闭，用延迟换准确率

**更换 Embedding 模型后必须重建集合**：

```bash
python -m scripts.init_rag --reset
# Docker
docker compose exec backend python -m scripts.init_rag --reset
docker compose restart backend
```

Chroma 是后端进程内全局句柄；`--reset` 后必须重启后端，否则运行中的服务仍持有旧集合。

### 5.2 离线评测

脚本：

```bash
cd backend
python -m scripts.eval_rag --compare     # 向量召回 vs 向量+重排，一次出对比
python -m scripts.eval_rag --no-rerank   # 只跑向量召回
python -m scripts.eval_rag --top-k 4     # 只跑重排模式
```

评测集 30 条：

- 域内自然问法 20 条
- 困难口语题 6 条（覆盖恢复、伤病、动作、增肌）
- 域外问题 4 条（蛋白粉品牌、补剂剂量、马拉松备赛、器械购买）

当前结果（`--compare`）：

| 指标 | 仅向量召回 | 向量召回 + LLM 重排 | 变化 |
| --- | --- | --- | --- |
| 域内 Recall@1 | 0.70 | 0.90 | +0.20 |
| 域内 Recall@4 | 1.00 | 1.00 | +0.00 |
| 域内 MRR | 0.8333 | 0.9375 | +0.1042 |
| 困难 Recall@4 | 1.00 | 1.00 | +0.00 |
| 合并 Recall@4 | 1.00 | 1.00 | +0.00 |

- 重排不改变召回上限（Recall@4 恒为 1.00），它把正确片段从第 2、3 位提到第 1 位，
  因此 **Recall@1 与 MRR 才是重排的真实收益指标**。
- 域内最低命中分 0.4965 与域外最高 top-1 分仍重叠，**没有非重叠的可过滤区间，
  不建议按单一相似度阈值硬过滤**；重排解决的是排序，不是判别。
- 知识库只有 11 个片段，Recall@4 参考价值有限；主要看 Recall@1、MRR 与域外分数。
- 报告：`backend/data/eval_report.md`（已通过 `.gitignore` 白名单纳入版本库）

---

## 6. 接口文档

统一返回：

```json
{ "code": 200, "msg": "查询成功", "data": null }
```

错误码：

- `200` 成功
- `400` 参数错误 / 非周一 `week_start` / 计划 JSON 校验失败
- `401` 未登录或 Token 失效
- `404` 项目 / 资源不存在或不属于当前用户
- `409` 仅用于计划生成：本周已有打卡且 `force=false`
- `500` 服务内部异常、LLM / RAG 调用失败

需要登录：`Authorization: Bearer {token}`。

### 6.1 业务接口：28 个 + health

| # | 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | GET | `/api/captcha` | 否 | 获取图形验证码（base64 PNG，120 秒有效，一次性） |
| 2 | POST | `/api/user/register` | 否 | 注册（必带验证码） |
| 3 | POST | `/api/user/login` | 否 | 登录（连续失败 3 次后要求验证码） |
| 4 | GET | `/api/fitness-project/list` | 是 | 项目列表 |
| 5 | POST | `/api/fitness-project/create` | 是 | 创建项目 |
| 6 | GET | `/api/fitness-project/{id}` | 是 | 项目详情 |
| 7 | PUT | `/api/fitness-project/{id}` | 是 | 修改项目 |
| 8 | DELETE | `/api/fitness-project/{id}` | 是 | 删除项目 |
| 9 | GET | `/api/chat/history` | 是 | 对话历史（`limit`/`before_id` 分页） |
| 10 | POST | `/api/chat/send` | 是 | 非流式 / `stream=true` 流式 |
| 11 | POST | `/api/plan/generate` | 是 | 生成/覆盖周计划 |
| 12 | GET | `/api/plan/current` | 是 | 最新计划或指定 `week_start` |
| 13 | POST | `/api/plan/checkin` | 是 | 动作打卡 |
| 14 | DELETE | `/api/plan/checkin` | 是 | 取消打卡 |
| 15 | GET | `/api/llm/stats` | 是 | 模型调用量与 token 消耗统计（`days` 1–30） |
| 16 | GET | `/api/post/list` | 是 | 动态流（`user_id`/`before_id` 可选，`limit` 1–50） |
| 17 | GET | `/api/post/detail/{id}` | 是 | 动态详情 |
| 18 | POST | `/api/post/create` | 是 | 发布动态（文字 + 最多 9 张图） |
| 19 | DELETE | `/api/post/{id}` | 是 | 删除自己的动态 |
| 20 | POST | `/api/post/like` | 是 | 点赞（幂等） |
| 21 | DELETE | `/api/post/like?post_id=` | 是 | 取消点赞 |
| 22 | GET | `/api/post/comment/list` | 是 | 评论列表（`before_id` 翻更早） |
| 23 | POST | `/api/post/comment` | 是 | 发表评论（≤300 字） |
| 24 | DELETE | `/api/post/comment/{id}` | 是 | 删除评论（本人或动态作者） |
| 25 | POST | `/api/upload/image` | 是 | 上传图片（multipart 字段 `file`） |
| 26 | GET | `/api/user/profile` | 是 | 我的主页资料与统计 |
| 27 | PUT | `/api/user/profile` | 是 | 修改昵称/简介/头像 |
| 28 | GET | `/api/user/{id}/profile` | 是 | 他人主页（不含训练数据） |
| — | GET | `/api/health` | 否 | 健康检查 |

### 6.2 聊天

历史分页（`limit` 取 1–200，默认 50；`before_id` 传当前最旧一条的 id 就继续往更早翻）：

```text
GET /api/chat/history?project_id=8&limit=50
GET /api/chat/history?project_id=8&limit=50&before_id=214
```

```json
{
  "code": 200,
  "msg": "查询成功",
  "data": {
    "items": [ { "id": 215, "role": "user", "content": "...", "references": [], "create_time": "2026-12-07 10:31:00" } ],
    "has_more": true
  }
}
```

服务端倒序取"最新的一页"再翻转成正序返回，前端直接插到列表尾部；往上翻时插到头部并把 `scrollTop` 补回，视野不跳。这样长对话不必一次把几百条全量渲染出来。

非流式：

```json
{
  "project_id": 1,
  "user_message": "帮我安排今天的训练"
}
```

返回：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "ai_content": "...",
    "references": [
      { "source": "fitness_knowledge", "snippet": "...", "score": 0.7046 }
    ]
  }
}
```

流式 `stream=true` 返回 `text/event-stream`，三类帧：

```text
data: {"type":"delta","content":"增量文本"}

data: {"type":"done","ai_content":"完整文本（含免责声明）","references":[...]}

data: {"type":"error","code":500,"msg":"错误描述"}
```

- `delta` 帧结构未变。
- `done.ai_content` 与数据库 assistant 内容一致；`done.references` 与落库 `references_json` 一致。
- 流式成功才落库；失败或中止不写记录。
- 流前错误仍返回普通 JSON；流中错误以 `error` 帧返回。

**上下文预算**：非流式与流式共用同一套裁剪逻辑，`build_history_messages()` 按
`CONTEXT_MAX_TOKENS` 估算 token 并保留最近 `CONTEXT_KEEP_RECENT` 条，
超出预算时从最旧的对话开始丢弃，并在 system_prompt 末尾追加一行省略提示；
数据库中的历史记录本身不删除，裁剪只作用于单次请求的上下文。

```text
token 估算：中文 1 字 ≈ 1 token，其余 4 字符 ≈ 1 token（偏保守的上界估计）
裁剪顺序：最近 10 条无条件保留 → 在预算内继续向前填充 → 更早的丢弃
```

### 6.3 训练计划

`POST /api/plan/generate`：

```json
{
  "project_id": 1,
  "week_start": "2026-11-30",
  "force": false
}
```

- 不传 `week_start`：当前周周一。
- 非周一：400。
- 已有同周计划：覆盖。
- 该周已有打卡且 `force=false`：409，`msg` 含打卡条数。
- `force=true`：覆盖并级联清除旧打卡。
- 模型 JSON 校验失败重试一次；仍失败 400，不写库。

计划返回包含：

```json
{
  "plan_id": 1,
  "week_start": "2026-11-30",
  "week_label": "11/30 - 12/06",
  "goal_snapshot": "增肌",
  "created_at": "...",
  "progress": { "completed": 1, "total": 20, "rate": 0.05 },
  "days": [
    {
      "day_index": 0,
      "day_label": "周一",
      "focus": "胸+三头",
      "is_rest": false,
      "items": [
        {
          "id": 1,
          "exercise": "卧推",
          "sets": 4,
          "reps": "8-10",
          "rest_seconds": 90,
          "note": "...",
          "completed": false
        }
      ]
    }
  ]
}
```

`GET /api/plan/current`：

- `?project_id=1`：最新一周计划。
- `?project_id=1&week_start=2026-11-30`：指定周计划；没有返回 `data:null`。
- `week_start` 不是周一返回 400。

### 6.4 打卡

```text
POST   /api/plan/checkin          body: {"item_id": 1}
DELETE /api/plan/checkin?item_id=1
```

返回：

```json
{
  "item_id": 1,
  "completed": true,
  "progress": { "completed": 1, "total": 20, "rate": 0.05 }
}
```

- 幂等：重复 POST 不报错；`completed_at` 不变。
- 取消不存在打卡也成功。
- `total` 只统计非休息日动作；`rate` 为 0–1 两位小数。

---

## 7. CI/CD

[.github/workflows/ci.yml](.github/workflows/ci.yml) 当前包含：

- 后端：Python **3.11**，`pip install -r requirements.txt` + `requirements-dev.txt`，**`pytest tests -q`**，`python -m compileall app scripts`，导入 `app.main`
- 前端：Node **20**，`npm ci --no-audit --no-fund`，`npm run build`
- Docker：构建 `./backend` 与 `./frontend` 镜像，**推送到 GHCR**（`ghcr.io/yangrkun/fitness-platform-backend` / `-frontend`），每次打两个 tag：`:latest` 和 `:<完整 commit sha>`

单测集中在 `backend/tests/`，共 **84 条**，分五组：

- `test_core_logic.py`（26 条，纯函数）：
  - `estimate_tokens` / `build_history_messages`：中文与英文的 token 折算、预算裁剪边界、最近 N 条必留、assistant 历史里的免责声明剥离
  - `strip_disclaimer_blocks` / `ensure_disclaimer`：无声明时补齐、单份时不动、多份时只留最后一份
  - `_parse_rank_order`：模型返回非 JSON / 坏 JSON / 越界序号 / 重复序号时的兜底，以及候选补齐不漏片段
  - `strip_json_fence`：计划生成结果的 ```json 围栏清洗
- `test_captcha.py`（11 条）：PNG 生成、易混字符排除、一次性消费、过期、失败计数阈值与窗口
- `test_api.py`（24 条，接口层）：用 `TestClient` 打真实路由，数据库换成临时 SQLite（`tests/conftest.py` 里替换 `get_db` 依赖），欢迎语打桩，全程不连 MySQL、不外呼模型。覆盖 401 未登录/假 token、跨用户 404、注册缺验证码/错验证码/重复用户名、登录 400→428 的懒触发阈值、带验证码登录后计数清零、项目 CRUD 与级联删除、计划 409 覆盖保护、进度计算、对话历史顺序
- `test_metrics.py`（6 条）：`record_llm_call` 落库字段与 `estimated` 标记、写库失败不影响主流程、`summarize` 按场景聚合、7 天窗口外数据被排除、`/api/llm/stats` 需登录、`days=90` 返回 400。测试把 `metrics._session_factory` 指向临时 SQLite，统计逻辑本身也在覆盖范围内
- `test_social.py`（15 条）：空动态拒绝、外链图片拒绝、9 张上限、动态流倒序与 `before_id`/`user_id` 过滤、点赞幂等与取消、评论顺序与计数、越权删动态/评论 404、主页默认资料与改资料、他人主页不泄露训练数据、上传转 JPEG 与拒收非图片、社区接口未登录 401

接口层测试的价值：这些是"改一行代码就可能静默坏掉"的约定（状态码 400/401/404/409/428），有了它重构 `routers/` 才有安全网——上面那次验证码改造里，前端就是靠 `428` 这个状态码做分支的。

核查结论：

- `frontend/package-lock.json` 存在，`npm ci` 可用。
- `backend/scripts/`、`backend/Dockerfile`、`frontend/Dockerfile` 均存在，workflow 没有引用失效路径。
- 后端 import 检查只设置 `JWT_SECRET`，不会连接数据库或启动 lifespan；可正常导入。
- `pip install` 当前未指定镜像；GitHub Actions 使用公网 Runner 时通常可直接安装 `chromadb==1.5.9`，若 Runner 出口受限，可在该步骤设置 `PIP_INDEX_URL` 指向可用镜像。此调整不是本地运行必需项，本轮未修改 workflow。

本地等价检查：

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests -q
python -m compileall app scripts
python -c "from app.main import app; print(app.title)"

cd ../frontend
npm ci
npm run build
```

启动命令：

```bash
cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 1
cd frontend && npm run build
```

> Chroma `PersistentClient` 为单进程模式；生产多 worker / 多实例前应先切换独立 Chroma 服务。

### 7.1 用 CI 产出的镜像运行（不本地构建）

CI 每次成功后，`backend` / `frontend` 镜像已经躺在 GHCR 上，本地不必再编译。`docker-compose.image.yml` 是覆盖文件，用 `!reset` 把 base 里的 `build:` 清掉，只留 `image:`：

```bash
# 拉取 CI 镜像（包为 public，无需 docker login）
docker compose -f docker-compose.yml -f docker-compose.image.yml pull backend frontend

# 启动（mysql 仍用官方镜像 + initdb 脚本，数据卷不变）
docker compose -f docker-compose.yml -f docker-compose.image.yml up -d
```

要复现某一次提交的产物，用完整 sha 指定 tag（CI 里打的是 40 位 sha，不是短 sha）：

```bash
IMAGE_TAG=97fdf2cdf26d6f59593099f3a04b9fefdc4e21ac \
  docker compose -f docker-compose.yml -f docker-compose.image.yml pull
IMAGE_TAG=97fdf2cdf26d6f59593099f3a04b9fefdc4e21ac \
  docker compose -f docker-compose.yml -f docker-compose.image.yml up -d
```

两点说明：

- **镜像可见性**：仓库是 public，但首次由 `GITHUB_TOKEN` 推送的 package 默认是 private，需要在 GitHub → Packages → 该包 → Package settings 里改成 public（本项目已改，匿名 `docker manifest inspect` 可直接读到）。保持 private 也可以，只是拉取前要 `echo $GITHUB_PAT | docker login ghcr.io -u <用户名> --password-stdin`，PAT 需带 `read:packages`。
- **配置不入镜像**：`backend/.env`（LLM key 等）仍然由 compose 的 `env_file` 挂进去，镜像里没有密钥。

未做的事：workflow 里没有 `deploy` job，即"自动部署到某台服务器"这一步没有实现。当前流水线定位是"验证 + 产出可交付镜像"，部署仍是手动 `pull && up -d`。

---

## 8. 已知限制

1. **无迁移框架**：`create_all` 只建缺失的表，不会给已有表加列；`chat_history.references_json` 必须手动 ALTER。
2. **Chroma 全局句柄**：`init_rag --reset` 后必须重启后端，运行中的进程不会自动换集合。
3. **对话上下文已做预算裁剪**：按 token 预算保留最近对话，更早的消息直接丢弃并在 system_prompt 中提示，未实现 LLM 摘要压缩。
4. **时间口径**：`week_start` 默认取后端服务器本地日期；前端“今日”取浏览器本地日期。部署时需保证二者时区一致。
5. **前端最近项目记忆不覆盖直接 URL**：`fitness_last_project_id` 在项目列表的正常入口和项目下拉切换时写入；直接输入 `/project/:id/chat` 不会更新。
6. **RAG 阈值**：当前域内与域外分数重叠，未设置硬过滤阈值；references 仅作展示和辅助判断。
7. **知识库规模小**：11 个片段，评测 Recall@4 参考价值有限，应优先看 Recall@1、MRR。
8. **重排增加延迟**：每条消息多一次大模型调用（实测 1.5-4 秒，重试路径最长约 10 秒），
   以延迟换准确率；可用 `RAG_RERANK_ENABLED=false` 关闭。知识库只有 11 个片段时，
   召回阶段已接近全量，重排的收益主要体现在排序而非筛选。
9. **成本统计口径**：非流式调用取厂商返回的 `usage`（准确值）；流式接口没开
   `stream_options.include_usage`，token 是本地按字符估算，前端会标注"（估算）"。
   `GET /api/llm/stats` 是全局聚合（单租户演示），多用户上线要按 `user_id` 过滤。
10. **成本只有 token 与耗时**：没有换算成人民币，因为不同厂商/模型单价不同，
    写死一个价格反而会误导；按 token 统计已经足够做优化对比。
11. **图片是单机磁盘**：动态图存后端本地目录（Docker 挂 `uploads_data` 卷），
    没有对象存储/CDN，也没有做图片审核；多实例部署前要换成 OSS 之类的共享存储。

## 9. 安全与免责

- 禁止把真实密钥、数据库密码写入源码或提交 Git；只通过 `backend/.env` / 根 `.env` 注入。
- 原型未包含邮箱验证、找回密码、限流、审计等生产能力。
- AI 生成的训练、饮食与安全建议仅供参考，不能替代医生或专业营养师；出现刺痛、胸闷、眩晕等情况请立即停止训练并就医。
