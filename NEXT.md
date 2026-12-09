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
| **P5** | 地图找附近场馆（高德）+ Mock 验证码登录（码显示在页面上） | 待做，2 天 |
| P6 | 测试补断言、README 重写、答辩稿更新、最终全量演示数据核对 | 待做，1.5 天 |

### 加分项（P6 之后再考虑，按性价比排序）

1. **补齐产品闭环**：生成下周计划时，把"上周完成率 / 哪些动作没做 / 平均 RPE"喂进提示词（改 `services/plan_service.py` 的提示词 + 一次查询）。答辩最好讲的一点。
2. **极简后台**：`user` 加 `role`，`/admin` 页做用户封禁、动态下架、`/llm/stats` 成本看板。半天。
3. **Alembic 迁移**：现在靠 `create_all` + 手写 ALTER 脚本（`sql/migrations/`），改字段容易漏。
4. **验证码接口限流**：同 IP 每分钟 5 次。
5. **知识库扩容**：现在只有 11 个片段，RAG 撑不住提问。
6. **后端镜像瘦身**：1.35GB → 目标 400MB 内。
7. **12 周计划**：目前只生成 1 周，"12 周"是名字不是能力，要么补生成要么改文案。

### 已知待核对

- `ProjectListView.vue` 在 P2 删掉了 973 行，只确认页面可用，没逐行核对是否连带丢功能。
- 答辩稿 `docs/答辩讲稿-终版.md` 停留在 P1 之前，缺 Tab/首页/PWA/社区/方案市场/关注私信。
- `test_social.py` 只断言状态码，没断言 msg，文案退化测试抓不到（P6 补）。

---

## 二、P5 任务书（地图找场馆 + Mock 验证码登录）

### 前置条件（必须先确认，否则不要开工）

- **高德 Key**：需要在 https://console.amap.com 申请「Web端（JS API）」Key + 安全密钥（jscode）。个人开发者免费额度足够演示。**没有 Key 就先只做第二部分（Mock 登录）**，地图部分等 Key 到位再做。
- Key 不进 git：前端用 `.env.local` 的 `VITE_AMAP_KEY` / `VITE_AMAP_SECURITY`，`.env.local` 已在 `.gitignore`；进 git 的只有 `.env.example` 里的占位名。CI 构建时没有 Key，**地图页必须能在无 Key 时降级成一段提示文字，不能白屏或构建失败**。

### 第一部分：附近场馆

目标：用户点「找场馆」，看到附近公园 / 健身房列表，能点开看距离与地址。

1. 后端加 `GET /api/place/nearby?lat&lng&keyword&page`：
   - 代理高德 **Web 服务 API**（`https://restapi.amap.com/v3/place/around`），Key 放后端环境变量 `AMAP_WEB_KEY`，**不要在前端直连 Web 服务 API**（会暴露 Key 且跨域）
   - `keyword` 默认 `健身房`，另一个快捷项 `公园`
   - 返回精简字段：`id / name / address / distance / type / location`，不要把高德原始 JSON 整个透传
   - 高德返回 `status != 1` 或超时，统一返回 502 + `场馆服务暂不可用`，前端 toast，不要 500
   - 加一层 60 秒内存缓存（同一坐标 + keyword 命中缓存），避免演示时连点把免费额度打光
2. 前端新增 `/places` 页（**不带底部 Tab**，入口放首页快捷入口「找场馆」）：
   - 顶部两个 chip：健身房 / 公园；列表显示名称、类型、距离（`800m` / `1.2km`）、地址
   - 位置来源：`navigator.geolocation`，拒绝授权时默认用石家庄市中心坐标（`38.0428, 114.5149`）并提示「已使用默认位置」
   - 地图展示用高德 JS API 的简易地图 + 标记点即可，**不要做自定义样式、不要做路线规划**
3. 测试（`tests/test_place.py`）：高德返回用 mock，覆盖成功、`status=1` 但 results 为空、高德报错→502、缓存命中不重复请求。

### 第二部分：Mock 验证码登录

目标：手机上演示时不用记用户名，输手机号 + 验证码就能进。

1. 后端：
   - `POST /api/user/send-code`（body `phone`）：生成 6 位数字码，存 `sms_code` 表（`phone / code / expire_at / used`，5 分钟有效，同手机号 60 秒内不许重发）
   - **不接真实短信**：接口直接把验证码放在响应里返回（`data.code`），前端显示在输入框下方并注明「演示环境，验证码直接显示」
   - `POST /api/user/login-by-code`（body `phone, code`）：校验未过期未使用 → 标记 used → 手机号不存在则自动注册（username = `u` + 手机号后 6 位，profile 昵称同）→ 返回和普通登录一样的 `token / user_id / username`
   - 错误语义：码错 400「验证码不正确」、过期 400「验证码已过期」、重发过快 429
2. 前端：`LoginView` 加「密码登录 / 验证码登录」分段；验证码模式下输手机号 → 点「获取验证码」→ 下方显示返回的码并 60 秒倒计时禁用按钮 → 提交走 `login-by-code`
3. 测试（`tests/test_login_code.py`）：发码成功、60 秒重发 429、码错 400、过期 400、新手机号自动注册、老手机号直接登录、码只能用一次。

### 验收清单

1. `pytest` ≥ 110 passed，`npm run build` 成功，三容器 healthy
2. 首页进「找场馆」→ 能看到健身房列表和距离 → 切「公园」列表变化 → 点某个场馆地图上有标记
3. 关掉后端 `AMAP_WEB_KEY` 重启 → 页面显示「场馆服务暂不可用」而不是白屏
4. 登录页切「验证码登录」→ 输入手机号拿到码 → 用码登录成功 → 退出再登一次，码已失效
5. 一条 commit 推上去，CI 绿（CI 里没有 AMAP Key，重点确认构建不报错）

---

## 三、给下一个 AI 的开场提示词（复制这段）

```text
项目在 C:\Users\Lenovo\fitness-platform（AI 健身教练，FastAPI + Vue3 + MySQL + ChromaDB）。
P1–P4 已完成：底部 Tab/首页/我的/协议/PWA、个人主页+社区动态、方案市场、关注+私信（3 秒轮询）。

第一步：完整读这三个文件，读完先不要改任何代码，用 10 行以内复述你理解的项目现状和下一步任务：
- AGENTS.md（项目地图 + 13 条"别踩坏的地方"）
- CLAUDE.md（工作约束：一次只做一步、WSL 跑 docker、/mnt/c 上的 git 陷阱）
- NEXT.md（剩余清单 + P5 任务书）

第二步：确认环境。
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose ps"
三个容器：fitness-mysql(3308) / fitness-backend(8001) / fitness-frontend(8081)
cd /c/Users/Lenovo/fitness-platform/backend && ./.venv/Scripts/python.exe -m pytest tests -q
基线应为 103 passed。不一致就先停下来查原因，不要继续。

第三步：做 P5，严格按这个顺序，每完成一小项停下来发我 git diff --stat：
1. 先做 Mock 验证码登录（不依赖任何 Key）：建 sms_code 表 + 两个接口 + 测试
2. 登录页加「验证码登录」分段 + 60 秒倒计时
3. 再做场馆：后端 GET /api/place/nearby 代理高德 Web 服务 API + 60 秒缓存 + mock 测试
4. 前端 /places 页：两个 chip、距离、地图标记、定位失败回落默认坐标
5. 按 NEXT.md 的验收清单逐条验证，提交推送等 CI 绿

约束：
- 不做教练/用户身份区分，不接真实支付、真实短信、第三方登录
- 不引入 Redis / Celery / WebSocket / UI 组件库 / 深色模式
- 不新增第 5 个 Tab
- 弹窗不要用 <Transition> 包，用 CSS keyframes
- 轮询只拉增量、离开页面必须 clearInterval（P4 已定的写法，别改回去）
- 演示数据一律写进 sql/seed_demo.sql
- 高德 Key 只能放后端环境变量和前端 .env.local，绝不写进代码与 git
- 一次只做一步，报错先说明原因再改，不要猜着重试
- 我编程基础弱，每步用一句话说清"改了什么、为什么"
```

---

## 四、如果上下文快满了

让新模型把最新的「当前进度 / 接口 / 表」三节写回 `AGENTS.md`，然后在新会话里重读三个文件。项目地图永远在仓库里，不依赖对话记忆。