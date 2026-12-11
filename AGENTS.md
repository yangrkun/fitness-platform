# AGENTS.md · 项目交接说明

> 这份文件是给**任何接手本项目的 AI 编码助手**看的。读完它再动代码，能省掉 90% 的摸索。
> 最后更新：2026-12-10（P6 预约闭环完成 + 底部 5 Tab 改版之后）。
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
  models.py          17 张表的 ORM 定义
  routers/           user / captcha / fitness_project / chat / plan / llm / post / upload / social / booking
  services/          业务逻辑（plan_service 提示词与落库；post_service 动态；profile_service 主页计数；
                     access.py 统一的 assert_owner / assert_project_owner）
  exercise_library.py  37 条动作库（名称/别名/步骤/要点/常见错误）
frontend/src/
  views/             HomeView 首页、ProjectListView 项目、ChatView 对话、PlanView 计划、
                     CoachView 教练（我的方案 / 方案市场）、PlanMarketDetailView 方案详情、
                     CommunityView 社区动态流、PostDetailView 动态详情、UserProfileView 个人主页、
                     MessagesView 会话列表、MessageChatView 聊天页、
                     PlacesView 附近场馆、PlaceDetailView 场馆详情、BookingView 我的预约、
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

## 3. 数据模型（17 张表）

| 表 | 关键字段 | 说明 |
|---|---|---|
| user | username, password_hash, phone | 密码不可逆哈希；`phone` 是验证码登录的匹配键（可空，老账号没有） |
| user_profile | user_id, nickname, avatar, bio | 主页资料；**独立成表**，`create_all` 能自动补建 |
| fitness_project | user_id, project_name, goal, profile_json | 一个项目一套档案与对话记忆 |
| chat_history | project_id, role, content, created_at | 支持 `before_id` 分页 |
| training_plan | project_id, week_start, is_public, price, title, summary, copied_from | 一周一份；P3 起可发布到方案市场 |
| training_plan_day | plan_id, day_index, day_label, focus, is_rest | **day_label 由服务端生成「第 N 天」** |
| training_plan_item | day_id, exercise, sets, reps, rest_seconds, completed | 动作条目 |
| plan_checkin | item_id, checked_at | 打卡 |
| post | user_id, content, images_json, like_count, comment_count | 社区动态，计数冗余存储 |
| post_like | post_id, user_id | `UNIQUE(post_id, user_id)`，点赞幂等 |
| post_comment | post_id, user_id, content, parent_id, reply_to_user_id, reply_to_nickname | 评论；**只做一层楼中楼**，`parent_id` 一律存根评论 id，回复别人时不新增层级 |
| user_follow | follower_id, followee_id | `UNIQUE(follower_id, followee_id)`，关注幂等 |
| direct_message | from_user_id, to_user_id, content(500), is_read | `INDEX(to_user_id, id)`，增量拉取与未读统计 |
| sms_code | phone, code, expire_at, used | 演示验证码，5 分钟有效，60 秒限频 |
| booking | user_id, place_id, place_name, place_address, place_lng/lat, booking_time, status | 场馆预约；**场馆信息是快照存库**，不依赖高德实时数据；`status` 只有 pending / cancelled，过期不写库，序列化时按 `booking_time` 临时算成 finished |
| llm_call_log | tokens, cost, latency | 成本统计，`/api/llm/stats` |
| admin_log | admin_id, action, target_type, target_id, detail | 后台操作留痕（禁用/启用用户、删动态、下架方案），只在 `/api/admin/*` 写 |

---

## 4. 接口

统一前缀 `/api`，除登录/注册/验证码外都要 `Authorization: Bearer <token>`。

- 账号：`POST /user/register`、`POST /user/login`（**返回 `data.token` / `user_id` / `username`**）、`PUT /user/username`（改 ID：body `username` 必须 10 位纯数字 + `password` 二次校验，重名 400）、`GET /captcha`、`POST /user/send-code`（**演示验证码直接放在 `data.code`**）、`POST /user/login-by-code`（按 `phone` 找账号；老账号没 phone 时回退 `u+后6位` 并把手机号补上；后 6 位撞了加 `_2` 后缀，绝不串号）
- 主页：`GET|PUT /user/profile`（自己）、`GET /user/{id}/profile`（他人，隐藏训练数据）
- 项目：`GET /fitness-project/list`、`POST /fitness-project/create`、`GET|PUT|DELETE /fitness-project/{id}`
- 对话：`POST /chat/send`（SSE 流式）、`GET /chat/history?project_id&limit&before_id`
- 计划：`POST /plan/generate`、`GET /plan/current?project_id&week_start`、`GET /plan/exercises`、`POST|DELETE /plan/checkin`
- 方案市场（P3）：`GET /plan/market`（公开方案列表，`before_id+limit`）、`GET /plan/market/{id}`、`GET /plan/mine`（我的全部计划）、`POST /plan/{id}/publish`、`POST /plan/{id}/copy`（body `project_id`，同周冲突 409）
- 动态：`GET /post/list?user_id&before_id&limit`、`GET /post/detail/{id}`、`POST /post/create`、`DELETE /post/{id}`、`POST|DELETE /post/like`、`GET /post/comment/list`、`POST /post/comment`（body 可带 `parent_id` 做回复）、`DELETE /post/comment/{id}`
- 关注（P4）：`POST|DELETE /follow/{user_id}`（幂等，关注自己 400）、`GET /follow/following|followers?user_id`
- 私信（P4）：`GET /message/conversations`（一次聚合 SQL 出最后一条 + 未读数）、`GET /message/with/{user_id}?before_id&after_id&limit`（**before_id 翻旧、after_id 拉新**）、`POST /message/send`（body `to_user_id, content`）、`POST /message/read/{user_id}`、`GET /message/unread-count`
- 场馆（P5）：**前端直连高德 JS API，没有后端接口**。`utils/amap.js` 动态加载脚本（Key 走 `VITE_AMAP_KEY`），`AMap.PlaceSearch.searchNearBy` 搜周边 5 公里，`utils/geo.js` 的 `filterPois` 过滤掉公园内部小点。**高德即使加 `extensions:'all'` 也不返回 `biz_time`，营业时间一律显示「暂无营业时间」，这是接口限制不是 bug**
- 预约（P6）：`POST /booking`（body `place_id, place_name, place_address, place_lng, place_lat, booking_time`）、`GET /booking/mine?before_id&limit`、`POST /booking/{id}/cancel`。规则：时间早于现在 400「预约时间已过」；同一用户同一场馆同一天已有 pending 返回 409「这天已经约过了」；别人的预约 404「预约不存在」；非 pending 取消 400「只有待使用的预约可以取消」
- 后台（A 档）：`GET /admin/stats`、`GET /admin/users`、`POST /admin/users/{id}/disable`（body `{"disabled": true|false}`，一个接口同时管禁用/解禁，没有单独的 `/enable`）、`GET /admin/posts`、`DELETE /admin/posts/{id}`、`GET /admin/plans`、`POST /admin/plans/{id}/unpublish`。全部走 `services/admin_guard.py` 的 `get_admin_user`，非管理员 403「无权限访问后台」；禁用后登录 403「账号已被禁用」；不能禁用自己 400。入口 `/admin`（路由 `meta.admin`，**不套 430 画框**，桌面宽版）。`AdminView.vue` 左侧菜单 6 项：数据看板（8 个统计卡）/ 用户管理 / 动态管理 / 方案管理 / 评论管理 / 模型成本
- 上传：`POST /upload/image`（multipart，字段名 `file`，返回 `/api/uploads/xxx.jpg`）
- 后台（B 档）：`GET /admin/bookings`（`page/page_size/status=pending|finished|cancelled`，`finished` 是按 `booking_time < now` 算出来的展示状态，不写库）、`GET /admin/comments`（带 `parent_id` 与 `reply_to_nickname`）、`DELETE /admin/comments/{id}`（硬删单条；删根评论时把楼中楼回复降级为 `parent_id=0` 而不连带删除；`post.comment_count` 减 1 但不低于 0）、`GET /admin/llm`（按 `scene` 聚合次数 / 总 token / 平均耗时 / 失败数 + 最近 20 条明细）。`stats` 额外返回 `direct_message_count`、`comment_count`、`today_new_booking`。**私信只给条数，后台不返回私信正文；模型成本只给 token 与耗时，不做金额换算**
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
16. **返回按钮统一用 `goBack(fallback)`**：历史里有上一页就 `router.back()`，没有（用户直接输 URL 进来）才 `router.replace(fallback)`。**绝对不要用 `router.push` 做返回**——消息页曾经因此变成 `/messages → /messages/6 → /messages` 的来回循环（已修，`724edf6`）。
17. **预约状态不要写库改成 finished**：库里只有 pending / cancelled，过期状态在 `_serialize` 里按时间算出来。写回库里会让「已取消」和「已过期」混在一起，取消规则就判断错了。
18. **评论只做一层楼中楼**：`post_comment.parent_id` 一律存**根评论 id**，`reply_to_user_id / reply_to_nickname` 单独记「回复的是谁」。子评论再被回复时仍然挂到同一根上（`root_id = parent.parent_id or parent.id`），不要做成无限嵌套——前端只渲染两层，第三层会平铺在第二层里。父评论被删时子评论降级成普通评论，不许一起删掉。
19. **PostCard 在详情页要传 `:detail-link="false"`**：同一个组件列表和详情页共用，详情页传了 `@open` 空函数，不传这个开关就会出现「查看详情」重复且点了没反应。
20. **改 ID 不能只改 username**：验证码登录靠 `user.phone` 找账号。允许改 ID 之后，`u+后6位` 这条老规则只对「还没绑 phone 的老账号」生效，且匹配成功要顺手把 phone 写回去；后 6 位撞了必须加后缀新建，否则会登进别人账号（`test_username.py` 有断言）。
21. **在 `/mnt/c` 上改文件后用 WSL 提交**：Windows 侧写完文件、WSL 里 `git add`，git 通过 9p 读到的是空白内容，**文件大小一样、`git diff --stat` 只显示 `1 insertion(+)`**，看起来成功了其实提交了空文件。正确写法见 `CLAUDE.md` 第四种陷阱：`cp` 到 `/tmp` → `git hash-object -w` → `git update-index --cacheinfo`，提交后 `git show HEAD:文件 | sha1sum` 复核。

---

## 6. 前端信息架构（5 Tab 版，2026-12-10 改版）

- 底部 5 个 Tab：社区 `/community`、消息 `/messages`、**首页 `/`（居中，44px 浅绿圆底）**、场地 `/places`（含我的预约入口）、我的 `/me`。进站默认落首页
  - 场地 Tab 进 `/places`，页头右上「我的预约」进 `/booking`；`/places`、`/places/:id`、`/booking` 都高亮「场地」
  - 方案广场不占 Tab，入口在首页宫格「我的方案」（`/coach?tab=mine`）；`/coach`、`/projects` 不占 Tab 高亮。因为不是 Tab 页，方案广场页头左上角保留返回按钮（历史里有上一页就 `router.back()`，否则回首页）
  - 中间圆底**只在激活时上底色**，非激活是透明（否则在别的页面看着像首页一直选中）
- Tab 只在 `meta.tab: true` 的页面显示；聊天页、计划页、动态详情、个人主页、私信聊天页、登录注册、协议页不显示。`/messages` 现在是 Tab 根页面，**不放返回箭头**
- 首页结构（去重后）：欢迎卡 → 教练简报 → 今日训练 → 本周进度 → 快捷问教练 → 2 宫格（新建计划 / 我的方案）→ 我的项目横滑 → 最新动态（只 2 条 + 「查看全部」）
  - 欢迎卡右侧「开始」：有项目进当前项目对话页，没项目打开建项目弹窗
  - **教练简报**是前端规则拼接，不调 LLM：有今日计划 → 「今天练{部位}，N 个动作，预计 M 分钟」；完成率 ≥80% → 「本周已完成 d/t 个动作，节奏很好」；本周 0 且非周一 → 「本周还没开练…」；无计划 → 「先定一个 8 周目标」
  - **本周进度**环形 SVG（r=34、线宽 6）中间是「动作完成数/动作总数」，口径与「我的」页「本周完成」一致（只算当前项目、跳过休息日）。下方文案：`本周完成 d/t 个动作 · 连续 s 天`，s 为 0 时改为 `d/t 个动作 · n 天有训练`
  - **连续天数**只能在本周计划内回溯（后端没给打卡时间），跨周不连续；这是已知限制，别当成全站打卡 streak
  - **今日训练卡整卡是链接**，跳 `/project/:id/plan`（本周计划）；不要再把它做成不可点的展示卡——首页唯一的「看本周计划」入口就是它
  - **快捷问教练**三个固定问题，点击跳 `/project/:id/chat?q=`，`ChatView` 用 `route.query.q` 预填输入框
  - 数字单位统一写「个动作」，**不要写「次」**——「次」会被理解为训练次数，和动作数不是一个口径
  - 项目数为 0 时，「新建计划」那格隐藏，改为欢迎卡下方一张主色大卡「开始制定第一个计划」，宫格剩「我的方案」1 格
  - **宫格不要再放社区/消息/我的/场地/预约**——这些已由底部 Tab 或场地页承担，放上去就是重复入口（用户明确要求砍掉的）
- 新建项目走 `components/ProjectFormModal.vue`，三个入口共用：首页大卡、首页宫格「新建计划」、项目列表顶部「+ 新建项目」。创建成功 toast 后 `router.replace('/project/{id}/chat')` 直达对话页，不走「回首页再点一次」
- 聊天页、计划页左上角返回用 `goBack`，回到进入前的页面
- 项目列表 `/projects`：只保留项目卡片 + 顶部新建按钮，**P2 已删掉重复的「今日训练」看板**，首页才是唯一的今日训练入口
- 社区 `/community`：动态流（发布弹窗、九宫格图、点赞、评论数、删除自己的）；详情 `/post/:id` 带评论列表；个人主页 `/u/:userId` 本人/他人共用，本人可改昵称、简介、头像
- 「我的」页头像卡可进自己的主页，统计为：训练项目 / 本周完成 / 发布动态
- 私信（P4）：`/messages` 会话列表、`/messages/:userId` 聊天页；两个页面各自 3 秒轮询，切后台停、回来立即补一次；从主页「私信」按钮可直接进聊天页
  - 底部「消息」Tab 带未读红点，取 `GET /api/message/unread-count`，30 秒轮询、切后台停、>99 显示 `99+`
  - 会话列表时间走 `utils/time.js` 的 `fxConversationTime`（刚刚 / X 分钟前 / HH:mm / 昨天 HH:mm / MM-DD）
  - 消息页顶部有搜索框，搜昵称或用户名（对应 `GET /api/user/search`，只返回 id/username/nickname/avatar/bio，**不返回手机号等私有字段**，排除自己），点结果直接进 `/messages/:userId`
  - 聊天页进入即置底，顶部点昵称进 `/u/:userId`
- 场地（P5）：底部 Tab「场地」→ `/places` 列表（健身房/公园，5 公里内，页头右上「我的预约」）→ `/places/:id` 详情（地图标记 + 预约弹窗 + 营业信息卡）
- 预约（P6）：详情页「预约」→ 选日期时间 → 提交 → 场地页右上「我的预约」或我的页进 `/booking` 看列表，可取消
- 全站视觉（P5）：`styles/main.css` 里一组 CSS 变量（`--radius-card` / `--shadow-card` / `--color-primary` / `--bg-page` 等），新组件一律用变量，不要写死颜色；`components/PageHeader.vue` 是统一标题栏
- PWA：`public/manifest.webmanifest` + `sw.js`（只缓存外壳，不缓存 JS/CSS）+ `icons/`。nginx 对 `/sw.js` 设 `no-cache`
- 我的页面「本周完成」只算当前项目，与首页数字保持一致

---

## 7. 当前进度与下一步

**已完成**：登录注册 + 图形验证码（懒触发风控）、项目 CRUD、SSE 流式对话、两阶段 RAG、结构化周计划、动作库与「怎么做」弹层、打卡、历史分页、LLM 成本统计、GitHub Actions CI、CI 镜像本地运行、底部 Tab + 首页 + 我的 + 协议页 + PWA（P1）；个人主页、发图文动态、动态流、点赞评论、图片上传（P2）；**P3 方案市场：发布 / 下架 / 市场列表 / 详情 / 解锁复制到自己项目，权限统一到 `services/access.py` 的 `assert_owner`**；**P4 关注 + 私信：关注/粉丝列表、主页关注按钮与计数、会话列表、聊天页（历史分页 + 增量拉取 + 标已读）、3 秒轮询、我的页总未读红点**；**P5 平台化：手机号验证码登录（演示码直接显示）、高德附近场馆、公园 POI 过滤、首页宫格化、全站视觉变量统一与 PageHeader**；**P6 预约闭环：`booking` 表 + 3 个接口 + `BookingView` + 详情页预约弹窗，seed 两条演示预约；随后做了验收修补：消息页返回循环、首页与项目列表的新建计划入口、底部 5 Tab 改版 + 首页宫格去重（8 格 → 4 格）、方案市场并入「商城」。118 条测试**；**P7 极简后台（A 档）：`admin_log` 表、`admin_guard.get_admin_user`、`/api/admin/*` 七组接口、`AdminView` 数据看板 + 用户/动态/方案管理，`demo` 是唯一管理员（`is_admin`），非管理员访问 `/admin` 弹回首页；同批补了评论区回复（一层楼中楼 + 「回复 @昵称」）和详情页隐藏重复的「查看详情」。125 条测试**；**验收补丁：`user.phone` 唯一列 + 验证码登录按手机号匹配、我的页可反复改 10 位数字 ID（需密码二次确认、重名 400），130 条测试**。

**当前主线**：用户在做最终验收，发现问题按「一个一个来」的方式逐个修，不批量开工。

**待办**
- 「我的」页目前还留着带未读角标的「消息」入口，而消息已经是底部 Tab，属于重复入口，下一轮验收时确认删不删
- 答辩稿 `docs/答辩讲稿-终版.md` 还停在 P1 之前，缺 5 Tab / 首页简报与进度环 / 场地 / 预约 / 方案广场 / 私信未读 / 评论区回复 / 后台
- 后台 B 档（预约列表、私信条数、模型成本页、搜索分页、评论管理）与 C 档（举报表、操作日志页面）尚未开工，A 档已预留 `admin_log` 与分页参数
- 预约时间只拦「早于现在」，没有上限（比如不许约 90 天以后）

**已知缺口**：`user.phone` 已补，但注册（`POST /user/register`）走的还是用户名+密码，不写 phone；两个手机号后六位相同已不会串号（会新建 `_2` 后缀账号），但这类账号的 ID 不是纯数字，后续要靠改 ID 自己整理。

**已确认的产品决策（别自己改回去）**

- 不做教练/用户身份区分，所有用户都能发布内容（像短视频的创作者与观众）
- 方案市场改名「方案广场」，取消价格与「解锁」叙述；`training_plan.price` 和 publish 的 `price` 参数保留兼容，前端恒传 0
- 不接真实短信、不接微信/QQ 登录（个人主体拿不到资质）
- 私信用轮询，不引入 WebSocket
- 目标是「按上架标准做、能跑能演示」，不真的上架
- **底部固定 5 个 Tab（社区/消息/首页/场地/我的），不再往宫格里塞 Tab 已有的入口**——旧文档里「不新增第 5 个 Tab、消息入口放我的页」那条已被用户推翻，别改回去
- 附近场馆与我的预约从首页宫格移出，统一收进场地 Tab，避免和 Tab 重复
- 首页形态以 P5 那版观感为基准（欢迎卡 + 宫格 + 服务平台感），后续只在其上修正

---

## 8. 工程约定

- 演示数据一律进 `sql/seed_demo.sql`，**不许手动点出来**，否则 `down -v` 就没了。改完 seed 必须验证**导两遍幂等**（同一份脚本执行两次，各表条数不变），当前 seed 含两条演示预约：`9801` 明天 19:00 待使用、`9802` 三天前已取消
- 一批功能一个 commit，推上去等 CI 绿再开下一批
- 后端新增接口要补 pytest（当前 130 条）
- 响应式优先：主要使用场景是手机，CSS 断点参考 640 / 720 / 900
- `docs/` 不进 git（答辩材料个人向）

---

## 9. 演示时的红线

不要说「用了微服务/Redis/消息队列」（没有）；不要说是真实支付/真实短信（是演示）；不要把「大模型对话」当亮点讲（这是基础项）；别承诺未实现的功能。