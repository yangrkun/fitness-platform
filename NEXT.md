# NEXT.md · 剩余工作清单与 P6 任务书

> 更新时间：2026-12-10。P5 已完成并推送（`58f7b61`，CI run 48461279357 全绿）。
> 本文件是给下一个接手的 AI 的任务书。先读 `AGENTS.md` 和 `CLAUDE.md`，再读这里。

---

## 一、还剩哪些内容

| 批次 | 内容 | 状态 |
|---|---|---|
| P1 | 底部 Tab、首页、我的、协议页、PWA | ✅ 完成 |
| P2 | 个人主页、发图文动态、动态流、点赞评论、图片上传 | ✅ 完成（84 条测试） |
| P3 | 方案市场：发布 / 下架 / 列表 / 详情 / 解锁复制 | ✅ 完成（87 条测试） |
| P4 | 关注 + 私信（3 秒轮询） | ✅ 完成（103 条测试） |
| P5 | 验证码登录、高德附近场馆、首页宫格化、全站视觉统一 | ✅ 完成（111 条测试） |
| **P6** | 预约闭环、`user.phone`、视觉细修、测试补断言、README | 待做，约 2 天 |
| P7 | 极简后台（用户封禁 / 动态下架 / 成本看板），用户看不到 | 待定 |
| —— | 答辩稿 `docs/答辩讲稿-终版.md` 重写 | 单独排，不是代码活 |

### 加分项（P7 之后再考虑）

1. **补齐产品闭环**：生成下周计划时把"上周完成率 / 哪些动作没做"喂进提示词（改 `services/plan_service.py`），答辩最好讲。
2. **Alembic 迁移**：现在靠 `create_all` + 手写 `sql/migrations/`。
3. **知识库扩容**：只有 11 个片段。
4. **后端镜像瘦身**：1.35GB → 400MB。
5. **验证码接口限流 / 尝试次数限制**：同 IP 每分钟 5 次，同码最多试 5 次。

---

## 二、P6 任务书

五块，**按顺序做，一块一停**。

### 第 1 块：预约闭环（核心，先做这个）

**表 `booking`**（`models.py` + `sql/init.sql`，`create_all` 自动补建，另写 `sql/migrations/2026-12-10_p6_booking.sql`）：

```
id, user_id, place_id(String 64), place_name, place_address,
place_lng(Float), place_lat(Float), booking_time(DateTime),
status(String 16) 默认 'pending', remark(String 100) 可空, create_time
索引 (user_id, id)
```

**场馆来自高德、本地没有场馆表，所以名称/地址/经纬度必须冗余存进来**，只存 poi id 的话 poi 一变记录就成了空壳。

**接口（新建 `routers/booking.py`）**

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/booking` | body：`place_id, place_name, place_address, place_lng, place_lat, booking_time, remark`；`booking_time` 必须晚于当前时间（早于则 400「预约时间已过」）；同一用户同一场馆同一天只能有一条 `pending`，冲突 409「这天已经约过了」 |
| GET | `/api/booking/mine` | `before_id + limit`，返回时**按 booking_time 与当前时间算显示状态**：`pending` 且时间已过 → 返回 `status = 'finished'`，不要写库、不要定时任务 |
| POST | `/api/booking/{id}/cancel` | 只能取消自己的、只能取消 `pending`，否则 404 / 400「只有待使用的预约可以取消」 |

**前端**

1. `PlaceDetailView` 的「预约」按钮接上：点击弹出时间选择（`<input type="datetime-local">`，最小值为当前时间 + 30 分钟），加一个可选备注输入（≤100 字），确认后调 `POST /api/booking`。成功 toast「预约成功」并把按钮变成「已预约」不可点（页面内状态即可，刷新后按接口返回为准）。
2. 新增 `/booking` 页（`BookingView.vue`，不带底部 Tab）：「我的预约」列表，卡片显示场馆名、地址、预约时间、状态标签（待使用 / 已使用 / 已取消）；待使用的有「取消」按钮（二次确认）。空态「还没有预约，去附近场馆看看」+ 跳 `/places` 的按钮。
3. 首页宫格「我的预约」从灰色占位改成真入口；「我的」页菜单也加一行「我的预约」。
4. 路由 `/booking`，requiresAuth，不加 meta.tab。

**测试 `tests/test_booking.py`**：创建成功、时间早于当前 400、同日重复 409、我的列表分页、别人的预约取消 404、已取消的再取消 400、过期显示为 finished。**断言 msg 不只断言状态码。**

### 第 2 块：给 user 补 phone 字段

- `models.py` 与 `init.sql` 给 `user` 加 `phone VARCHAR(20) UNIQUE NULL`
- `login-by-code` 改成按 `phone` 查用户：查到直接登录；查不到则创建用户并写入 phone（`username` 仍用 `u + 后6位`，若撞名就加随机后缀）
- 手工迁移脚本 `sql/migrations/2026-12-10_p6_user_phone.sql`，在运行库执行并把已有 `u` 开头的演示账号的 phone 留空（NULL 不参与唯一约束冲突）
- 补两条测试：同一手机号二次登录不重复建号、phone 唯一

### 第 3 块：视觉细节修补（走查时记下的问题）

1. **首页下方大留白**：375×812 下「我的项目」到 TabBar 之间空出约 200px。加一块「最新动态」预览（取 `/post/list?limit=2`，两张精简卡片，点进动态详情），或加一张「今日建议」卡。二选一，不要都加。
2. **欢迎卡文字断行**：「今天：上肢与核心自重训练 · 已完成 0/5」在 375 下 `0/5` 被挤到第二行。缩短文案为「今天：上肢与核心 · 0/5」，或把进度做成右侧小环/小胶囊。
3. **场馆详情页中间留白**：信息卡下方到固定底栏之间大片空白。补两块内容：营业时间/电话（高德 poi 有 `tel` 就显示，没有就显示「暂无」）+ 一行「距你 97m · 运动场馆」；或者放一个「周边场馆」横滑（复用列表数据，最多 3 个）。
4. **详情页底部栏与卡片重复显示距离**：底栏左边改成「营业中 / 暂无营业信息」，距离只留在卡片里。
5. **地图标记不明显**：默认蓝点太小，换成 32px 的自定义 marker（简单圆形 + 主色描边即可，不要找图片素材）。

### 第 4 块：测试补断言

- `test_social.py` 现在只断言状态码，补上对 `msg` 的断言（删动态、删评论、关注自己、私信发给自己这几条）
- 跑全量，目标 **≥ 125 passed**

### 第 5 块：README 重写

- 项目定位改成「AI 健身教练 + 本地运动场馆服务」，功能列表按 P1–P6 分组
- 加一张架构图（mermaid，别贴图片）：浏览器 → nginx(frontend) → FastAPI → MySQL / Chroma；外部依赖 高德 JS API、LLM API
- 本地启动三步：`.env` 准备（列出要填的变量名，**不写真实值**）→ `docker compose up -d --build` → 打开 8081 / 演示账号
- 演示账号表：demo / kai / lin，统一 `FitDemo2026!`
- 已知限制一节：支付是死的、短信是演示码、私信用轮询、12 周计划实际只生成 1 周

### 验收清单

1. `pytest` ≥ 125 passed，`npm run build` 成功，三容器 healthy
2. 场馆详情点「预约」→ 选时间 → 提交成功 → 「我的预约」能看到这条，状态「待使用」
3. 同一个场馆同一天再约一次 → 提示「这天已经约过了」
4. 「我的预约」取消 → 二次确认后状态变「已取消」；已取消的再点没有取消按钮
5. 演示账号 demo 用验证码登录时，因为 demo 的 phone 是空的，会创建一个新账号——这一点要跟用户说明，演示时不要用 demo 的手机号登录，否则会看到"空账号"
6. 375 宽度逐页扫：首页、/places、/places/:id、/booking、/messages、/me 都无横向溢出、无大块留白
7. 一条 commit 推上去，CI 绿

---

## 三、给下一个 AI 的开场提示词（复制这段）

```text
项目在 C:\Users\Lenovo\fitness-platform（AI 健身教练 + 社区 + 私信 + 附近场馆，FastAPI + Vue3 + MySQL + ChromaDB）。
P1–P5 已完成并推送，当前要做 P6。

第一步：完整读这三个文件，读完不要改代码，用 10 行以内复述现状和下一步任务：
- AGENTS.md（项目地图 + 15 条"别踩坏的地方"）
- CLAUDE.md（工作约束 + /mnt/c 上的三种 git 陷阱）
- NEXT.md（P6 任务书）

第二步：确认环境。
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose ps"
cd /c/Users/Lenovo/fitness-platform/backend && ./.venv/Scripts/python.exe -m pytest tests -q
基线：111 passed。不一致就停下查原因。

第三步：按 NEXT.md 的 P6 任务书做，一块一停：
1. booking 表 + 三个接口 + 前端预约弹窗与 /booking 页 + tests/test_booking.py
2. user 加 phone 字段，login-by-code 改按 phone 查
3. 视觉五处修补（首页留白、欢迎卡断行、详情页留白、底栏重复距离、地图标记）
4. test_social.py 补 msg 断言
5. README 重写

约束：
- 不做教练/用户身份区分，不接真实支付、真实短信、第三方登录
- 不引入 Redis / Celery / WebSocket / UI 组件库 / 深色模式
- 不新增第 5 个 Tab
- 弹窗不用 <Transition>，用 CSS keyframes
- 轮询只拉增量、离开页面必须 clearInterval
- 路由 state 不能塞 reactive Proxy，传之前展开成普通对象
- 高德 Key 只走环境变量，改完必须 docker compose build frontend 才生效
- 演示数据一律写进 sql/seed_demo.sql
- 一次只做一步，报错先说明原因再改，不要猜着重试
- 我编程基础弱，每步用一句话说清"改了什么、为什么"
```

---

## 四、如果上下文快满了

让新模型把最新的「当前进度 / 接口 / 表」三节写回 `AGENTS.md`，然后在新会话里重读三个文件。项目地图永远在仓库里。