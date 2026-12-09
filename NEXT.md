# NEXT.md · 剩余工作清单与 P3 任务书

> 更新时间：2026-12-09。当前 HEAD `6e69254`（P2 已完成）。
> 本文件是给下一个接手的 AI 的任务书。先读 `AGENTS.md` 和 `CLAUDE.md`，再读这里。

---

## 一、还剩哪些内容（按优先级）

### 主线：P3 → P6

| 批次 | 内容 | 预估 |
|---|---|---|
| **P3** | 训练方案：发布到方案市场 + 解锁演示（复制方案）+ 权限校验统一 `assert_owner` | 2 天 |
| **P4** | 关注 + 私信（3 秒轮询，不做 WebSocket） | 2 天 |
| **P5** | 地图找场馆（高德 JS SDK）+ Mock 验证码登录（验证码直接显示在页面上） | 2 天 |
| **P6** | seed 全量演示数据、测试补到 ~95 条、README 重写、答辩稿更新 | 1.5 天 |

### 加分项（做完 P6 再考虑，按性价比排序）

1. **补齐产品闭环**：生成下周计划时，把"上周完成率 / 哪些动作没做 / 平均 RPE"作为上下文喂给提示词。改动很小（`services/plan_service.py` 的提示词 + 一次 DB 查询），但答辩时是最好讲的一点 —— 现在系统是"计划完不成也不会变"。
2. **极简后台**：`user` 加 `role` 字段（'user' / 'admin'），`/admin` 页：用户列表 + 封禁、动态下架、`/llm/stats` 成本看板。半天。
3. **Alembic 迁移**：现在靠 `create_all` 建表，改字段会失效。属于"上架标准"的必要项，但不是演示项。
4. **验证码接口限流**：同 IP 每分钟 5 次，防刷。
5. **知识库扩容**：现在只有 11 个片段，太少，RAG 效果撑不住提问。补到 50+ 片段。
6. **后端镜像瘦身**：1.35GB → 目标 400MB 以内。
7. **12 周计划**：目前只生成 1 周，"12 周"是项目名不是实际能力。要么改文案，要么支持生成后续周。

### 已知待核对

- `ProjectListView.vue` 在 P2 删掉了 973 行，只确认了页面可用，没逐行核对有没有连带丢掉功能。
- 答辩稿 `docs/答辩讲稿-终版.md` 停留在 P1 之前，缺 Tab/首页/PWA/社区/方案市场。

---

## 二、P3 任务书（照着做，一次一步）

### 目标

让"教练"Tab 有真实内容：用户能把自己生成好的周计划**发布**成方案，其他人能看到、能"解锁"（演示支付）并**复制**到自己项目里直接跟练。

### 数据库改动（`backend/app/models.py` + `sql/init.sql`）

给 `training_plan` 加 5 个字段：

```python
is_public  = Column(Boolean, default=False, nullable=False)
price      = Column(Numeric(8, 2), default=0, nullable=False)
title      = Column(String(60), default="")        # 发布时填，方案市场卡片标题
summary    = Column(String(200), default="")       # 一句话说明，如"新手 4 天分化，徒手+哑铃"
copied_from = Column(Integer, nullable=True)       # 复制来源 plan_id，用于统计"被解锁 N 次"
```

`sql/init.sql` 同步加列。注意 `create_all` 不会给已存在的表加列，容器里已有的表要手动 `ALTER TABLE`（写进 `sql/init.sql` 之外，单独执行一次）。

### 后端接口（`backend/app/routers/plan.py`）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/plan/market?before_id&limit` | 公开方案列表，返回 id/title/summary/price/作者昵称/作者头像/动作数/被复制次数 |
| GET | `/api/plan/market/{plan_id}` | 方案详情：7 天 × 动作清单（只读） |
| POST | `/api/plan/{plan_id}/publish` | body：`title / summary / price / is_public`，只能发布自己的计划。`price=0` 视为免费 |
| POST | `/api/plan/{plan_id}/copy` | body：`project_id`，深拷贝 plan → day → item 到自己的项目。**目标项目该周已有计划时返回 409**，前端提示"该周已有计划" |

规则：

- 复制出来的计划 `is_public=False`、`copied_from=源id`，`completed=False`（打卡不复制）
- 复制要保证是"快照"：源计划以后改了不影响已复制的
- 作者本人看自己的公开方案，按钮显示"这是你发布的"

### 权限校验统一

新建 `backend/app/services/access.py`：

```python
def assert_owner(db_obj, user_id: int):
    if db_obj is None:
        raise HTTPException(404, "资源不存在")
    if db_obj.user_id != user_id:
        raise HTTPException(403, "无权操作")
```

接到 `post.py`、`fitness_project.py`、`plan.py` 所有删除/修改接口上，替换掉现在散落的 if 判断。

### 前端

1. **教练 Tab 改指向 `/coach`**（现在跳最近项目对话）。新建 `views/CoachView.vue`：
   - 上半："我的方案" —— 自己各项目已生成的周计划卡片，带"发布"按钮（弹窗填标题/简介/价格）
   - 下半："方案市场" —— 公开方案卡片流（标题、作者头像昵称、动作数、价格、解锁 N 次）
   - 空态要写文案，不能白屏
2. **`views/PlanMarketDetailView.vue`**（路由 `/coach/:planId`）：
   - 顶部标题 + 作者 + 价格
   - 7 天折叠清单，动作含组数次数
   - 底部固定按钮："解锁并加入我的项目" → 选项目 → 成功 toast："演示环境，未接入支付，已为你复制该方案"
3. `api/index.js` 补 4 个接口封装。
4. 路由里 `/coach` 加 `meta: { tab: true }`。

### 演示数据（`sql/seed_demo.sql`）

造 **3 个公开方案**，作者分别是 @kai、@lin、@demo：

- 阿凯："新手 3 天全身起步" 免费，"徒手 + 弹力带，适合零基础"
- 小林："跑步 + 核心 4 周" ¥19.9
- demo："增肌 12 周 · 上肢推拉腿" ¥39.9

每个方案 1 周 7 天，其中 3~4 个训练日、共 15~20 个动作，动作名**必须取自 `exercise_library.py` 的 37 个**。

### 测试（`backend/tests/test_market.py`）

补 10 条左右：market 列表、详情、发布非本人 403、发布后出现在列表、复制成功、复制到已有计划的周 409、复制不允许别人的 project_id、价格 0 免费、未公开方案详情 404、`assert_owner` 统一后原有接口不回归。

基线：改完 `pytest` 应 **≥ 94 passed**。

### 验收清单（做完逐条自己过一遍）

1. `pytest` 全绿，`npm run build` 成功，三容器 healthy
2. 首页 → 教练 Tab → 看到"我的方案"和 3 个市场方案
3. 把 demo 项目 8 的周计划发布（标价 39.9，填标题简介）→ 市场第一条出现它
4. 退出登录 `/u/6`（阿凯）→ 打开自己方案 → 复制到一个新项目 → 计划页能看到这套动作
5. 复制到已有计划的周 → 弹"该周已有计划"，不覆盖
6. 别人的动态/方案删除按钮不出现，强行调接口返回 403
7. 一条 commit 推上去，CI 绿

---

## 三、给下一个 AI 的开场提示词（复制这段）

```text
项目在 C:\Users\Lenovo\fitness-platform（AI 健身教练，FastAPI + Vue3 + MySQL + ChromaDB）。

第一步：完整读这三个文件，读完先不要改任何代码，用 10 行以内向我复述你理解的项目现状和下一步任务：
- AGENTS.md（项目地图：启动命令、12 张表、接口、六个别踩坏的地方、产品决策红线）
- CLAUDE.md（工作方式约束：一次只做一步、必须在 WSL 里跑 docker、改完前端要重建）
- NEXT.md（剩余清单 + P3 任务书）

第二步：确认环境。Windows 本机没有 docker，全部走 WSL：
wsl -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose ps"
应该是 fitness-mysql / fitness-backend / fitness-frontend 三个容器，端口 3308 / 8001 / 8081。
跑一遍后端测试确认基线：cd backend && ./.venv/Scripts/python.exe -m pytest tests -q（应为 84 passed）。

第三步：开始做 NEXT.md 里的 P3，严格按这个顺序，每完成一小项就停下来把 git diff --stat 发给我确认，我同意后再继续：
1. models.py + sql/init.sql 加 5 个字段，写 ALTER TABLE，重启后端确认不报错
2. 新建 services/access.py，把 assert_owner 接到 post / fitness_project / plan
3. plan.py 加 market 列表、market 详情、publish、copy 四个接口
4. 补 test_market.py，跑 pytest 全绿
5. 前端 CoachView + PlanMarketDetailView + 路由 + api 封装
6. seed_demo.sql 造 3 个公开方案（动作名必须取自 exercise_library.py 的 37 个）
7. 重建前端，按 NEXT.md 的验收清单逐条验证，最后提交推送等 CI 绿

约束：
- 不要做教练/用户身份区分，不要接真实支付（解锁按钮只弹"演示环境，未接入支付"）
- 不要引入 Redis / Celery / WebSocket / UI 组件库 / 深色模式 / 动作配图
- 演示数据一律写进 sql/seed_demo.sql，不要在页面上手点
- 一步一步来，不要一次改十几个文件；遇到报错先定位再改，不要猜着重试
- 我编程基础弱，每步用一句话说清"现在改了什么、为什么"，别一次甩长篇
```

---

## 四、如果上下文快满了

让新模型把最新的"当前进度 / 接口 / 表"三节写回 `AGENTS.md`，然后在新会话里重开一次，从头再读这三个文件。项目地图永远在仓库里，不依赖对话记忆。