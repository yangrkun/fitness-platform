# NEXT.md · 剩余工作清单与 P5 任务书

> 更新时间：2026-12-09。P4 已完成（关注 + 私信，HEAD 见 `git log`）。
> 本文件是给下一个接手的 AI 的任务书。先读 `AGENTS.md` 和 `CLAUDE.md`，再读这里。

---

## 一、还剩哪些内容（按优先级）

| 批次 | 内容 | 状态 |
|---|---|---|
| P1 | 底部 Tab、首页、我的、协议页、PWA | ✅ 完成 |
| P2 | 个人主页、发图文动态、动态流、点赞评论、图片上传 | ✅ 完成 |
| P3 | 方案市场：发布 / 下架 / 列表 / 详情 / 解锁复制、`assert_owner` 统一 | ✅ 完成（87 条测试） |
| P4 | 关注 + 私信（3 秒轮询，不做 WebSocket） | ✅ 完成（103 条测试） |
| **P5** | 地图找场馆（高德 JS API）、Mock 验证码登录、全站视觉统一（首页宫格化） | 待做，2~3 天 |
| P6 | 场馆预约闭环、测试补断言、README 重写、答辩稿更新 | 待做 |
| P7 | 极简后台（用户封禁 / 动态下架 / 成本看板）——用户看不到，排在最后 | 待定 |

### P6 预告：场馆预约（用户已确认"后面加"）

现在**不做**，只需在 P5 的场馆详情页留好位置。真正做的时候是这四样：

1. 表 `booking`：`id / user_id / place_id / place_name / place_address / place_lng / place_lat / booking_time / status / create_time`
2. 接口：`POST /api/booking`、`GET /api/booking/mine`、`POST /api/booking/{id}/cancel`
3. 页面：场馆详情页的「预约」按钮弹时间选择；「我的」加「我的预约」列表
4. 状态：`待使用 → 已使用 / 已取消`。**不写定时任务**，进页面时按 `booking_time` 与当前时间比较算显示状态

关键约束：场馆来自高德，本地没有场馆表，所以预约**必须把名称/地址/经纬度冗余存进 booking**，只存 poi id 的话 poi 一变记录就成空壳。

### 加分项（P6/P7 之后再考虑，按性价比排序）

1. **补齐产品闭环**：生成下周计划时，把"上周完成率 / 哪些动作没做 / 平均 RPE"喂进提示词（改 `services/plan_service.py`）。答辩最好讲的一点。
2. **极简后台**：`user` 加 `role`，`/admin` 页做用户封禁、动态下架、`/llm/stats` 成本看板。半天。
3. **Alembic 迁移**：现在靠 `create_all` + 手写 ALTER 脚本（`sql/migrations/`）。
4. **验证码接口限流**：同 IP 每分钟 5 次。
5. **知识库扩容**：现在只有 11 个片段，RAG 撑不住提问。
6. **后端镜像瘦身**：1.35GB → 目标 400MB 内。
7. **12 周计划**：目前只生成 1 周，"12 周"是名字不是能力。

### 已知待核对

- `ProjectListView.vue` 在 P2 删掉了 973 行，只确认页面可用，没逐行核对是否连带丢功能。
- 答辩稿 `docs/答辩讲稿-终版.md` 停留在 P1 之前，缺 Tab/首页/PWA/社区/方案市场/关注私信。
- `test_social.py` 只断言状态码，没断言 msg，文案退化测试抓不到（P6 补）。

---

## 二、P5 任务书

目标：让用户能看到的每个页面都像一个"健康服务平台"，并且多两样能演示的东西——附近场馆地图、手机号验证码登录。**后台管理系统不在本轮范围**（那是 P7，用户看不到）。

三块内容，**严格按这个顺序做，一次一步**。

### 第 1 块：Mock 验证码登录（不依赖任何外部 Key，先做这个）

1. 表 `sms_code`（`models.py` + `sql/init.sql`，`create_all` 能自动补建）：
   `id / phone(String 20) / code(String 6) / expire_at / used / create_time`，索引 `(phone, id)`
2. `POST /api/user/send-code`（body `phone`）：
   - 校验手机号格式（11 位、1 开头），不对返回 400「手机号格式不正确」
   - 同手机号 60 秒内重复请求返回 429「发送太频繁，请稍后再试」
   - 生成 6 位随机码，`expire_at = now + 5min`
   - **不接真实短信**，直接把码放在响应里返回 `data.code`，并附 `data.tip = "演示环境，验证码直接显示"`
3. `POST /api/user/login-by-code`（body `phone, code`）：
   - 码错 400「验证码不正确」、过期 400「验证码已过期」、已用过 400「验证码已失效」
   - 手机号不存在则自动注册：`username = "u" + 手机号后 6 位`，`user_profile.nickname` 同 username
   - 返回结构与普通登录一致：`data.token / user_id / username`
   - 校验通过后把 `used` 置 1
4. 前端 `LoginView` 加分段「密码登录 / 验证码登录」：
   - 验证码模式：手机号输入 → 「获取验证码」按钮（点击后 60 秒倒计时禁用）→ 拿到码后**在按钮下方显示一行小字「演示验证码：123456」**，旁边标注「演示环境，未接短信」
   - 提交走 `login-by-code`，成功后和普通登录一样存 `fitness_token` 并跳首页
5. 测试 `tests/test_login_code.py`（至少 7 条）：发码成功、格式错误 400、60 秒重发 429、码错 400、过期 400、新手机号自动注册、老手机号直接登录、码只能用一次。

### 第 2 块：附近场馆（高德 JS API，**只用一个 Key，后端不改**）

已拿到的凭据（用户已在控制台创建，绑定服务 = Web端）：
- Key 与安全密钥**已经写进本机 `frontend/.env.local` 和根目录 `.env`**，变量名 `VITE_AMAP_KEY` / `VITE_AMAP_SECURITY`
- **`NEXT.md` 会进 git，所以这里不写明文 Key。需要取值就读上面两个文件，不要打印到控制台或写进代码。**

**为什么不用后端代理**：JS API 自带 `AMap.PlaceSearch` 插件，能在浏览器里直接搜附近 POI，后端一行不用改。代价是 Key 进前端 bundle，演示项目可接受（JS API 的 Key 本来就设计成前端使用，配合安全密钥）。

**注入 Key（这里最容易只做一半，两处都要）**：

1. 本地 dev：`frontend/.env.local`（已由我填好真实 Key，`.gitignore` 已覆盖）
   ```
   VITE_AMAP_KEY=<真实值，见本机文件>
   VITE_AMAP_SECURITY=<真实值，见本机文件>
   ```
2. Docker 构建：`frontend/.dockerignore` 排除了 `.env*`，所以镜像里读不到，必须走 build args：
   - `frontend/Dockerfile`：在 `RUN npm run build` 之前加
     ```
     ARG VITE_AMAP_KEY=""
     ARG VITE_AMAP_SECURITY=""
     ENV VITE_AMAP_KEY=$VITE_AMAP_KEY
     ENV VITE_AMAP_SECURITY=$VITE_AMAP_SECURITY
     ```
   - 根目录 `docker-compose.yml` 的 frontend.build 加 `args: { VITE_AMAP_KEY: "${VITE_AMAP_KEY:-}", VITE_AMAP_SECURITY: "${VITE_AMAP_SECURITY:-}" }`
   - 根目录 `.env`（已 gitignore）加两行同名变量
   - `frontend/.env.example` 加两个空占位名并注释说明
3. **无 Key 必须能跑**：CI 里没有 Key。用动态加载——先判 `import.meta.env.VITE_AMAP_KEY`，为空就不加载脚本，页面显示「地图未配置」提示卡，**不能白屏、不能构建失败**。

**页面**：

1. 新路由 `/places`（不带底部 Tab）：`PlacesView.vue`
   - 顶部两个 chip：健身房 / 公园（默认健身房）
   - 列表项：名称、类型、距离（`800m` / `1.2km`）、地址
   - 定位用 `navigator.geolocation`；拒绝授权或超时，回落到石家庄中心 `38.0428, 114.5149`，顶部一行提示「已使用默认位置」
   - 地图用 JS API 简易地图 + 标点，**不做自定义样式、不做路线规划、不做街景**
2. 新路由 `/places/:id`（不带 Tab）：`PlaceDetailView.vue`
   - 接收列表页传来的完整 poi 对象（名称 / 地址 / 经纬度 / 类型 / 距离）**存在路由 state 或 query，不要只传 id**（高德没有本地库，id 查不回来）
   - 上半屏地图（一个标记），下半屏场馆信息
   - 底部一个「预约」按钮：**本轮只做占位**——点击弹 toast「演示环境，预约功能即将上线」，代码里留注释 `// P6: 接 POST /api/booking，字段见 NEXT.md`
3. 首页宫格加「附近场馆」入口，跳 `/places`

**测试**：这块不打网络请求，写接口测试意义不大。改为前端手动验收（见下面清单）。如果坚持要测试，只测纯函数：`formatDistance(meters)` → `800m` / `1.2km`。

### 第 3 块：全站视觉统一（不写新功能，但决定第一眼印象）

1. 首页 `HomeView`：顶部改成**欢迎卡**形态——一句问候 + 昵称 + 今天的训练状态，绿色系渐变背景、大圆角；下面一排**宫格入口**（8 个，两行四列）：今日训练 / 我的方案 / 方案市场 / 附近场馆 / 社区 / 我的预约（灰掉，标「即将上线」）/ 打卡记录 / 消息
2. 统一各页标题栏：`/places`、`/messages`、`/community`、`/me` 用同一套顶部样式（左侧返回或标题、右侧操作），间距和字号一致
3. 统一卡片：白底、`border-radius: 16px`、浅阴影，全站沿用同一组变量；颜色只用一个主色（现有绿色）不新增色系
4. 底部 Tab 不动，仍是四个

**不要做的事**：不引入 UI 组件库、不做深色模式、不做骨架屏以外的加载动画、不重写已有的社区/方案市场页面逻辑（只调样式）。

### 验收清单

1. `pytest` ≥ 110 passed，`npm run build` 成功，三容器 healthy
2. 登录页切「验证码登录」→ 输入手机号 → 拿到码 → 用码登录成功；退出再登一次，同一个码提示已失效；连点两次「获取验证码」，第二次提示频繁
3. 首页点「附近场馆」→ 列表出现健身房和距离 → 切「公园」列表变化 → 点一个场馆进详情，地图上有标记
4. 详情页点「预约」→ 弹「演示环境，预约功能即将上线」
5. `docker compose build frontend && up -d frontend` 后，**8081 端口上地图也能正常显示**（证明 build args 通了，这是最容易漏的一步）
6. 临时删掉根 `.env` 里的 `VITE_AMAP_KEY` 重新 build，页面显示「地图未配置」而不是白屏；恢复后再 build 一次
7. 一条 commit 推上去，CI 绿（CI 无 Key，重点确认构建通过）

---

## 三、给下一个 AI 的开场提示词（复制这段）

```text
项目在 C:\Users\Lenovo\fitness-platform（AI 健身教练 + 社区 + 私信，FastAPI + Vue3 + MySQL + ChromaDB）。
P1–P4 已完成：底部 Tab/首页/我的/协议/PWA、个人主页+社区动态、方案市场、关注+私信（3 秒轮询）。

第一步：完整读这三个文件，读完先不要改任何代码，用 10 行以内复述你理解的项目现状和下一步任务：
- AGENTS.md（项目地图 + 13 条"别踩坏的地方"）
- CLAUDE.md（工作约束：一次只做一步、WSL 跑 docker、/mnt/c 上的三种 git 陷阱）
- NEXT.md（剩余清单 + P5 任务书）

第二步：确认环境。
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose ps"
三个容器：fitness-mysql(3308) / fitness-backend(8001) / fitness-frontend(8081)
cd /c/Users/Lenovo/fitness-platform/backend && ./.venv/Scripts/python.exe -m pytest tests -q
基线应为 103 passed。不一致就先停下来查原因，不要继续。

第三步：做 P5，严格按这个顺序，每完成一小项停下来发我 git diff --stat：
1. sms_code 表 + send-code / login-by-code 两个接口 + tests/test_login_code.py
2. 登录页加「验证码登录」分段 + 60 秒倒计时 + 页面上显示演示验证码
3. 高德 JS API 接入：Key 走 .env.local（本地）和 Docker build args（镜像，两处都要写），无 Key 时降级提示不白屏
4. /places 场馆列表页（健身房/公园切换、距离、定位回落默认坐标）
5. /places/:id 详情页（地图标记 + 预约按钮占位，完整 poi 对象用路由 state 传，不要只传 id）
6. 首页宫格化 + 全站标题栏/卡片视觉统一
7. 按 NEXT.md 的验收清单逐条验证（特别注意第 5、6 条：Docker 里地图能用、无 Key 不白屏），提交推送等 CI 绿

约束：
- 不做教练/用户身份区分，不接真实支付、真实短信、第三方登录
- 不引入 Redis / Celery / WebSocket / UI 组件库 / 深色模式
- 不新增第 5 个 Tab，后台管理系统不做（那是后面的 P7）
- 弹窗不要用 <Transition> 包，用 CSS keyframes
- 轮询只拉增量、离开页面必须 clearInterval（P4 已定的写法，别改回去）
- 地图 Key 绝不能写进代码里，也不能出现在 commit 中
- 演示数据一律写进 sql/seed_demo.sql
- 一次只做一步，报错先说明原因再改，不要猜着重试
- 我编程基础弱，每步用一句话说清"改了什么、为什么"
```

---

## 四、如果上下文快满了

让新模型把最新的「当前进度 / 接口 / 表」三节写回 `AGENTS.md`，然后在新会话里重读三个文件。项目地图永远在仓库里，不依赖对话记忆。