# AGENTS.md · 项目交接说明

> 这份文件是给**任何接手本项目的 AI 编码助手**看的。读完它再动代码，能省掉 90% 的摸索。
> 最后更新：2026-12-10（P5 平台化完成之后）。
> 改完任何一批功能，请顺手更新本文件里的「当前进度」和「接口/数据表」两节。

---

## 0. 一句话定位

AI 健身教练（Web + 可装到桌面）：用户描述目标与条件 → 大模型基于 RAG 知识库对话 → 生成结构化周训练计划 → 打卡记录进度。现在正在把它从「单用户工具」扩成「带社区的 App」。

演示账号：`demo / FitDemo2026!`。另外两个演示账号 `kai`、`lin` 同密码（答辩演示双人私信用）。

---

## 1. 三分钟跑起来

```bash
# 全部在 WSL 里执行（Windows 本机没有 docker.exe）
docker compose up -d --build          # mysql:3308 / backend:8001 / frontend:8081
docker compose ps                     # 三个容器应为 healthy / Up
```

- 打开 http://localhost:8081
- 后端测试：`cd backend && ./.venv/Scripts/python.exe -m pytest tests -q`（Windows）或容器内 `pytest`
- 首次启动会执行 `sql/init.sql` + `sql/seed_demo.sql`，**数据全自动恢复**；`docker compose down -v` 后重来约 44 秒

---

## 2. 技术栈与目录

Vue3 + Vite（前端）｜FastAPI + SQLAlchemy（后端）｜MySQL 8（业务数据）｜Chroma（RAG 知识库）｜Docker Compose

```
backend/app/
  main.py            FastAPI 入口（含 /api/uploads 静态挂载）
  models.py          15 张表的 ORM 定义
  routers/           user / captcha / fitness_project / chat / plan / llm / post / upload / social
  services/          业务逻辑（plan_service 提示词与落库；post_service 动态；profile_service 主页计数；
                     access.py 统一的 assert_owner / assert_project_owner）
  exercise_library.py  37 条动作库（名称/别名/步骤/要点/常见错误）
frontend/src/
  views/             HomeView 首页、ProjectListView 项目、ChatView 对话、PlanView 计划、
                     CoachView 教练（我的方案 / 方案市场）、PlanMarketDetailView 方案详情、
                     CommunityView 社区动态流、PostDetailView 动态详情、UserProfileView 个人主页、
                     MessagesView 会话列表、MessageChatView 聊天页、
                     PlacesView 附近场馆、PlaceDetailView 场馆详情、
                     ProfileView 我的、LegalView 协议、LoginView / RegisterView
  components/        TabBar 底部导航、LegalGate 首启协议弹窗、ProjectFormModal、CaptchaField、
                     ToastHost、ConfirmDialog、UserAvatar、PostCard、PostComposer、ExerciseSheet、
                     PageHeader 统一标题栏
  utils/             fx.js（fxPrice / fxWeekRange）、time.js（fxChatTime）、
                     amap.js（loadAmap 动态加载高德 JS API）、geo.js（formatDistance / filterPois）
  router/index.js    路由 + 登录拦截
  api/index.js       所有接口封装（统一 res.data.data 取数）
sql/                 init.sql 建表、seed_demo.sql 演示数据
docs/                答辩稿等，**已加入 .git/info/exclude，不进 git**
```

---

## 3. 数据模型（15 张表）

| 表 | 关键字段 | 说明 |
|---|---|---|
| user | username, password_hash | 密码不可逆哈希 |
| user_profile | user_id, nickname, avatar, bio | 主页资料；**独立成表**，`create_all` 能自动补建 |
| fitness_project | user_id, project_name, goal, profile_json | 一个项目一套档案与对话记忆 |
| chat_history | project_id, role, content, created_at | 支持 `before_id` 分页 |
| training_plan | project_id, week_start, is_public, price, title, summary, copied_from | 一周一份；P3 起可发布到方案市场 |
| training_plan_day | plan_id, day_index, day_label, focus, is_rest | **day_label 由服务端生成「第 N 天」** |
| training_plan_item | day_id, exercise, sets, reps, rest_seconds, completed | 动作条目 |
| plan_checkin | item_id, checked_at | 打卡 |
| post | user_id, content, images_json, like_count, comment_count | 社区动态，计数冗余存储 |
| post_like | post_id, user_id | `UNIQUE(post_id, user_id)`，点赞幂等 |
| post_comment | post_id, user_id, content | 评论 |
| user_follow | follower_id, followee_id | `UNIQUE(follower_id, followee_id)`，关注幂等 |
| direct_message | from_user_id, to_user_id, content(500), is_read | `INDEX(to_user_id, id)`，增量拉取与未读统计 |
| sms_code | phone, code, expire_at, used | 演示验证码，5 分钟有效，60 秒限频 |
| llm_call_log | tokens, cost, latency | 成本统计，`/api/llm/stats` |

---

## 4. 接口

统一前缀 `/api`，除登录/注册/验证码外都要 `Authorization: Bearer <token>`。

- 账号：`POST /user/register`、`POST /user/login`（**返回 `data.token` / `user_id` / `username`**）、`GET /captcha`、`POST /user/send-code`（**演示验证码直接放在 `data.code`**）、`POST /user/login-by-code`（手机号不存在则自动注册 `u+后6位`）
- 主页：`GET|PUT /user/profile`（自己）、`GET /user/{id}/profile`（他人，隐藏训练数据）
- 项目：`GET /fitness-project/list`、`POST /fitness-project/create`、`GET|PUT|DELETE /fitness-project/{id}`
- 对话：`POST /chat/send`（SSE 流式）、`GET /chat/history?project_id&limit&before_id`
- 计划：`POST /plan/generate`、`GET /plan/current?project_id&week_start`、`GET /plan/exercises`、`POST|DELETE /plan/checkin`
- 方案市场（P3）：`GET /plan/market`（公开方案列表，`before_id+limit`）、`GET /plan/market/{id}`、`GET /plan/mine`（我的全部计划）、`POST /plan/{id}/publish`、`POST /plan/{id}/copy`（body `project_id`，同周冲突 409）
- 动态：`GET /post/list?user_id&before_id&limit`、`GET /post/detail/{id}`、`POST /post/create`、`DELETE /post/{id}`、`POST|DELETE /post/like`、`GET /post/comment/list`、`POST /post/comment`、`DELETE /post/comment/{id}`
- 关注（P4）：`POST|DELETE /follow/{user_id}`（幂等，关注自己 400）、`GET /follow/following|followers?user_id`
- 私信（P4）：`GET /message/conversations`（一次聚合 SQL 出最后一条 + 未读数）、`GET /message/with/{user_id}?before_id&after_id&limit`（**before_id 翻旧、after_id 拉新**）、`POST /message/send`（body `to_user_id, content`）、`POST /message/read/{user_id}`、`GET /message/unread-count`
- 场馆（P5）：**前端直连高德 JS API，没有后端接口**。`utils/amap.js` 动态加载脚本（Key 走 `VITE_AMAP_KEY`），`AMap.PlaceSearch.searchNearBy` 搜周边 5 公里，`utils/geo.js` 的 `filterPois` 过滤掉公园内部小点
- 上传：`POST /upload/image`（multipart，字段名 `file`，返回 `/api/uploads/xxx.jpg`）
- 统计：`GET /llm/stats?days=1..30`、`GET /health`

---

## 5. 几个别踩坏的地方

1. **计划日标签**：提示词里已禁止写星期几，落库时 `day_label` 由 `day_index` 强制生成「第 N 天」。前端再用 `week_start + day_index` 算真实日期与「今天」徽章。别改回让模型自由发挥。
2. **动作名必须受控**：提示词里锁定了 `exercise_library.py` 的 37 个动作名。模型自由命名会导致前端「怎么做」匹配不上。
3. **SSE 流式**：`/chat/send` 是 `text/event-stream`，nginx 那段 `proxy_buffering off` 不能删，否则前端看不到逐字输出。
4. **RAG 两阶段**：先向量召回，再用 LLM 重排（阈值 0.70 已否决，重排分 0.90 可用）。改检索请先看 `services/` 里的阈值常量。
5. **登录态**：前端存 `fitness_token` / `fitness_username`（localStorage），401 自动跳登录页。
6. **中文写库**：用 `docker exec fitness-mysql mysql --default-character-set=utf8mb4 ...`，**漏掉这个参数中文会变乱码**（已踩过）。
7. **动态图片**：上传后存 `backend/data/uploads`（Docker 挂 `uploads_data` 卷），经 `/api/uploads/` 静态访问。nginx 有 `client_max_body_size 8m`，别删；后端单张上限 5MB，统一转 JPEG、长边 1600。
8. **动态计数**：`post.like_count / comment_count` 是冗余字段，点赞、评论、删评论都在同一事务里重算，别只改明细表不改计数（主页获赞数直接读它）。
9. **404 / 403 语义不要统一**：社交模块（删动态、删评论）一律返回 404 隐藏资源是否存在；项目、方案返回 403。`assert_owner(obj, user_id, hide=True)` 就是给前者用的。`test_api.py` 里有断言写死了「项目不存在或不属于当前用户」的文案，别改成 403。
10. **复制方案是快照**：`copy_plan` 必须 new 对象再 add，绝不能把源 day/item 挂到新 plan 上（会把原作者的方案搬空）。同周冲突靠唯一键 `uk_training_plan_project_week` + `IntegrityError` 兜底，不要改成先查后插。
11. **弹窗不要用 `<Transition>` 包**：`ConfirmDialog` 曾经因为 enter/leave 类打架卡在 `opacity: 0`（视觉白屏、v-if 摘不掉）。现在统一用 CSS keyframes 入场，新组件照这个写。
12. **轮询只拉增量**：聊天页用当前最大 id 当 `after_id`，会话列表也是静默刷新。别每 3 秒重拉整页——`with` 接口的 `after_id` 就是为这个加的，删掉它等于轮询退化。
13. **轮询必须能被关掉**：`onUnmounted` 里 `stopPolling()`（`clearInterval`）+ `removeEventListener('visibilitychange')`；定时器内部先判 `document.visibilityState === 'visible'`。漏一个就会在后台一直发请求。
14. **高德 Key 只走环境变量**：`VITE_AMAP_KEY` / `VITE_AMAP_SECURITY` 在 `frontend/.env.local`（本地）和根 `.env`（Docker build args）。`.dockerignore` 排除了 `.env*`，所以**只改文件不重新 build 不会生效**。无 Key 时 `amap.js` 直接 reject，页面走降级卡，CI 才不会挂。
15. **路由 state 不能塞 reactive Proxy**：`history.pushState` 做结构化克隆，Proxy 会导致克隆失败、退化整页跳转。传之前展开成普通对象（`{ ...place }`）。场馆详情页就是靠这条把 poi 数据带过去的。

---

## 6. 前端信息架构（2026-12 改造）

- 底部 4 个 Tab：首页 `/`、教练 `/coach`、社区 `/community`、我的 `/me`
- 教练 `/coach`：分段切换「我的方案」/「方案市场」。我的方案可发布（标题/简介/价格）与下架（二次确认）；方案市场卡片点进 `/coach/:planId`，底部「解锁并加入我的项目」→ 选项目 → 复制（演示环境不接支付）
- 聊天页、计划页左上角返回都是回首页，不是项目列表
- Tab 只在 `meta.tab: true` 的页面显示；聊天页、计划页、动态详情、个人主页、会话列表、私信聊天页、登录注册、协议页不显示
- 项目列表 `/projects`：**P2 已删掉重复的「今日训练」看板**，只保留项目卡片；首页才是唯一的今日训练入口
- 社区 `/community`：动态流（发布弹窗、九宫格图、点赞、评论数、删除自己的）；详情 `/post/:id` 带评论列表；个人主页 `/u/:userId` 本人/他人共用，本人可改昵称、简介、头像
- 「我的」页头像卡可进自己的主页，统计为：训练项目 / 本周完成 / 发布动态；菜单区有「消息」入口，带总未读角标（>99 显示 99+）
- 私信（P4）：`/messages` 会话列表、`/messages/:userId` 聊天页，都不带底部 Tab；两个页面各自 3 秒轮询，切后台停、回来立即补一次；从主页「私信」按钮可直接进聊天页
- 场馆（P5）：首页宫格「附近场馆」→ `/places` 列表（健身房/公园，5 公里内）→ `/places/:id` 详情（地图标记 + 预约按钮，**预约是占位，P6 接**）
- 首页（P5）：顶部欢迎卡（问候 + 今日训练进度 + 开始）+ 8 宫格（今日训练/我的方案/方案市场/附近场馆/社区/消息/我的预约·灰/我的）+ 我的项目横滑
- 全站视觉（P5）：`styles/main.css` 里一组 CSS 变量（`--radius-card` / `--shadow-card` / `--color-primary` / `--bg-page` 等），新组件一律用变量，不要写死颜色；`components/PageHeader.vue` 是统一标题栏
- PWA：`public/manifest.webmanifest` + `sw.js`（只缓存外壳，不缓存 JS/CSS）+ `icons/`。nginx 对 `/sw.js` 设 `no-cache`
- 我的页面「本周完成」只算当前项目，与首页数字保持一致

---

## 7. 当前进度与下一步

**已完成**：登录注册 + 图形验证码（懒触发风控）、项目 CRUD、SSE 流式对话、两阶段 RAG、结构化周计划、动作库与「怎么做」弹层、打卡、历史分页、LLM 成本统计、GitHub Actions CI、CI 镜像本地运行、底部 Tab + 首页 + 我的 + 协议页 + PWA（P1）；个人主页、发图文动态、动态流、点赞评论、图片上传（P2）；**P3 方案市场：发布 / 下架 / 市场列表 / 详情 / 解锁复制到自己项目，权限统一到 `services/access.py` 的 `assert_owner`，87 条测试**；**P4 关注 + 私信：关注/粉丝列表、主页关注按钮与计数、会话列表、聊天页（历史分页 + 增量拉取 + 标已读）、3 秒轮询、我的页总未读红点，103 条测试**；**P5 平台化：手机号验证码登录（演示码直接显示）、高德附近场馆（列表 + 详情 + 地图标记）、公园 POI 过滤、首页宫格化、全站视觉变量统一与 PageHeader，111 条测试**。

**下一步（P6）**：场馆预约闭环（`booking` 表 + 3 个接口 + 我的预约页，把详情页那个占位的「预约」按钮接上）、视觉细节修补（详见 `NEXT.md` 里列的三处）、README 重写、`test_social.py` 补 msg 断言。再往后 P7 极简后台（用户看不到，排在最后）。答辩稿 `docs/答辩讲稿-终版.md` 还停在 P1 之前，需要单独重写。

**已知缺口**：`user` 表没有 `phone` 字段，验证码登录靠 `u+后6位` 反推账号，两个手机号后六位相同会登进同一账号。演示碰不到，真上架必须补一列 `phone VARCHAR(20) UNIQUE`。

**已确认的产品决策（别自己改回去）**

- 不做教练/用户身份区分，所有用户都能发布内容（像短视频的创作者与观众）
- 支付是死的：可标价、有「解锁」按钮，点了提示「演示环境，未接入支付」
- 不接真实短信、不接微信/QQ 登录（个人主体拿不到资质）
- 私信用轮询，不引入 WebSocket
- 目标是「按上架标准做、能跑能演示」，不真的上架

---

## 8. 工程约定

- 演示数据一律进 `sql/seed_demo.sql`，**不许手动点出来**，否则 `down -v` 就没了
- 一批功能一个 commit，推上去等 CI 绿再开下一批
- 后端新增接口要补 pytest（当前 111 条）
- 响应式优先：主要使用场景是手机，CSS 断点参考 640 / 720 / 900
- `docs/` 不进 git（答辩材料个人向）

---

## 9. 演示时的红线

不要说「用了微服务/Redis/消息队列」（没有）；不要说是真实支付/真实短信（是演示）；不要把「大模型对话」当亮点讲（这是基础项）；别承诺未实现的功能。