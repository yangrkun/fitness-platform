# NEXT.md · 剩余工作清单与 P4 任务书

> 更新时间：2026-12-09。P3 已完成（HEAD 见 `git log`）。
> 本文件是给下一个接手的 AI 的任务书。先读 `AGENTS.md` 和 `CLAUDE.md`，再读这里。

---

## 一、还剩哪些内容（按优先级）

| 批次 | 内容 | 状态 |
|---|---|---|
| P1 | 底部 Tab、首页、我的、协议页、PWA | ✅ 完成 |
| P2 | 个人主页、发图文动态、动态流、点赞评论、图片上传 | ✅ 完成 |
| P3 | 方案市场：发布 / 下架 / 列表 / 详情 / 解锁复制、`assert_owner` 统一 | ✅ 完成（87 条测试） |
| **P4** | 关注 + 私信（3 秒轮询，不做 WebSocket） | 待做，2 天 |
| P5 | 地图找场馆（高德 JS SDK）+ Mock 验证码登录（码显示在页面上） | 待做，2 天 |
| P6 | seed 全量演示数据、测试补到 ~95、README 重写、答辩稿更新 | 待做，1.5 天 |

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
- 答辩稿 `docs/答辩讲稿-终版.md` 停留在 P1 之前，缺 Tab/首页/PWA/社区/方案市场。
- `test_social.py` 只断言状态码，没断言 msg，文案退化测试抓不到（P6 补）。

---

## 二、P4 任务书（关注 + 私信）

### 目标

能关注人、能被关注，能给关注的人发私信；消息 3 秒轮询刷新，不做 WebSocket。

### 数据库（`models.py` + `sql/init.sql` + `sql/migrations/`）

```python
class UserFollow(Base):            # 关注关系
    id, follower_id, followee_id, create_time
    UniqueConstraint("follower_id", "followee_id")

class DirectMessage(Base):         # 私信
    id, from_user_id, to_user_id, content(String 500), is_read, create_time
    index(to_user_id, id)
```

新表用 `create_all` 就能建，**这次不需要 ALTER 老表**。`sql/init.sql` 同步加上，`seed_demo.sql` 加几条关注和 2 组对话。

### 接口（新建 `routers/social.py`，别塞进 user.py）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/follow/{user_id}` | 关注；已关注返回 200 幂等；关注自己 400 |
| DELETE | `/api/follow/{user_id}` | 取关，幂等 |
| GET | `/api/follow/following?user_id` | 某人关注了谁（含昵称、头像） |
| GET | `/api/follow/followers?user_id` | 谁的粉丝 |
| GET | `/api/message/conversations` | 会话列表：对方信息 + 最后一条消息 + 未读数，按最后消息倒序 |
| GET | `/api/message/with/{user_id}?before_id&limit` | 与某人的消息，倒序分页 |
| POST | `/api/message/send` | body：`to_user_id, content`；不能发给自己 |
| POST | `/api/message/read/{user_id}` | 把某人发来的消息标已读 |
| GET | `/api/message/unread-count` | 总未读，给底部 Tab 红点用 |

规则：

- 私信只允许发给**互相关注**的人？→ 不要。允许发给任何已关注你的人或你关注的人即可，别做互关限制，演示时容易卡住
- `content` 1~500 字，空返回 400
- 会话列表里对方已注销或无 profile，昵称回落 username
- 未读数用 `COUNT(is_read=0)`，别缓存

### 前端

1. `/coach` 不动；新增 `/messages` 会话列表页、`/messages/:userId` 聊天页（**不带底部 Tab**，和聊天页一致）
2. 底部 Tab 的「社区」不动，红点加在「我的」上（`/me` 里放"消息"入口）——**不要新增第 5 个 Tab**，信息架构已经定了
3. `UserProfileView`（`/u/:id`）加关注按钮：未关注「关注」、已关注「已关注」（点一下取关）、自己看不显示；旁边加「私信」按钮
4. 消息轮询：进入聊天页 `setInterval(3000)` 拉增量（用最后一条 id 当 `before_id` 的反向），**离开页面必须 `clearInterval`**（`onUnmounted`），否则会泄漏请求
5. 会话列表也 3 秒轮询，但只在页面可见时轮（`document.visibilityState`），切到后台停掉
6. 未读数：`/me` 页进入时拉一次，消息页已读后刷新

### 测试（`tests/test_social_follow.py`）

至少 8 条：关注/取关幂等、关注自己 400、粉丝列表、会话列表未读数、发消息成功、发空消息 400、消息分页、标已读后未读数归零。断言 msg 而不只是状态码。

### 验收清单

1. `pytest` ≥ 95 passed，`npm run build` 成功，三容器 healthy
2. demo 关注阿凯 → 阿凯主页按钮变「已关注」→ 点一下变回「关注」
3. demo 给阿凯发一条私信 → 会话列表出现 → 进入聊天页 → 用另一个浏览器窗口以阿凯身份登录，3 秒内能看到这条消息
4. 阿凯未读数 > 0，进聊天页后归零
5. 自己在自己主页看不到关注/私信按钮
6. 一条 commit 推上去，CI 绿

---

## 三、给下一个 AI 的开场提示词（复制这段）

```text
项目在 C:\Users\Lenovo\fitness-platform（AI 健身教练，FastAPI + Vue3 + MySQL + ChromaDB）。

第一步：完整读这三个文件，读完先不要改任何代码，用 10 行以内复述你理解的项目现状和下一步任务：
- AGENTS.md（项目地图 + 11 条"别踩坏的地方"）
- CLAUDE.md（工作约束：一次只做一步、WSL 跑 docker、/mnt/c 上的 git 陷阱）
- NEXT.md（剩余清单 + P4 任务书）

第二步：确认环境。
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose ps"
三个容器：fitness-mysql(3308) / fitness-backend(8001) / fitness-frontend(8081)
cd /c/Users/Lenovo/fitness-platform/backend && ./.venv/Scripts/python.exe -m pytest tests -q
基线应为 87 passed。不一致就先停下来查原因，不要继续。

第三步：做 P4（关注 + 私信），严格按这个顺序，每完成一小项停下来发我 git diff --stat：
1. models.py + init.sql + migrations 加 user_follow / direct_message 两张表，重启后端确认建表成功
2. 新建 routers/social.py，先只写关注四个接口 + 测试
3. 再写私信四个接口 + 未读数 + 测试
4. 前端：UserProfileView 加关注/私信按钮
5. 前端：/messages 会话列表 + /messages/:userId 聊天页 + 3 秒轮询（离开页面必须 clearInterval）
6. seed 补关注关系与两组对话
7. 按 NEXT.md 的验收清单逐条验证，提交推送等 CI 绿

约束：
- 不做教练/用户身份区分，不接真实支付、真实短信、第三方登录
- 不引入 Redis / Celery / WebSocket / UI 组件库 / 深色模式
- 不新增第 5 个 Tab，消息入口放在「我的」页里
- 弹窗不要用 <Transition> 包，用 CSS keyframes（ConfirmDialog 已经踩过这个坑）
- 演示数据一律写进 sql/seed_demo.sql
- 一次只做一步，报错先说明原因再改，不要猜着重试
- 我编程基础弱，每步用一句话说清"改了什么、为什么"
```

---

## 四、如果上下文快满了

让新模型把最新的「当前进度 / 接口 / 表」三节写回 `AGENTS.md`，然后在新会话里重读三个文件。项目地图永远在仓库里，不依赖对话记忆。