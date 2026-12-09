# CLAUDE.md

**动手前先完整读 `AGENTS.md`**，那里有启动命令、12 张表、全部接口、六个"别踩坏的地方"、产品决策红线和工程约定。本文件只补充"怎么干活"。

## 硬性工作方式

1. **一次只做一步**。不要一口气改十几个文件。每完成一小步，先 `git diff --stat` 给用户看，等他确认再继续。
2. **Windows + WSL 混合环境**：项目在 `C:\Users\Lenovo\fitness-platform`（WSL 里是 `/mnt/c/Users/Lenovo/fitness-platform`）。**Windows 本机没有 docker.exe**，所有 docker / git 命令必须走 WSL：
   ```bash
   wsl -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose ps"
   ```
   长命令或多行脚本先写成 `.sh` 文件再执行，不要用 PowerShell 嵌套引号（中文和 `$()` 会被解释坏）。
3. **后端测试**：`cd backend && ./.venv/Scripts/python.exe -m pytest tests -q`（Windows 侧）。改后端必须让测试全绿，当前基线 **84 passed**。
4. **前端改完必须重建**：`cd frontend && npm run build`，再 `docker compose build frontend && docker compose up -d frontend`，否则 8081 还是旧文件。
5. **演示数据只写 `sql/seed_demo.sql`**，不要靠在页面上手点造数据。
6. **一批功能一个 commit**，推 GitHub 等 CI 绿再开下一批。仓库 `https://github.com/yangrkun/fitness-platform`。

## /mnt/c 上的 git 陷阱（踩过两次，务必按这个判）

WSL 通过 9p 挂载访问 Windows 盘时，git 的 stat 缓存和 diff 读文件都会出错，表现为两种假象：

1. **假干净**：文件内容改了，`git status` / `git diff` 却显示没改动。判断是否真改，用哈希对比：
   ```bash
   git hash-object 文件    # 与 git rev-parse HEAD:文件 对比，不同才是真改了
   ```
   确认改了但 `git add` 不生效时，先 `touch 文件` 再 `git add`。

2. **假截断**：`git diff` 输出的末尾可能是半行，甚至显示文件被截断、删掉了几十行。**不要据此去"修复"文件**。正确做法是把工作区和 HEAD 都复制到 /tmp 再比：
   ```bash
   cp sql/init.sql /tmp/i.sql && git show HEAD:sql/init.sql > /tmp/h.sql && diff /tmp/i.sql /tmp/h.sql
   ```

拿不准的时候，永远信 `/tmp` 里的副本，不要信 `/mnt/c` 上的 `git diff`。

3. **假未暂存**：`git status` 一直显示某文件 `M`（甚至 `git diff --stat` 显示删了几十行），但 `sha1sum` 对比 `/tmp` 副本和 `git show HEAD:文件` 完全一致。这种情况下**不要 commit**——一提交就会真的把内容删掉。确认一致后直接放着，或者 `git update-index --refresh`，别去"修"。（2026-12-09 在 `sql/seed_demo.sql` 上出现过，P4 seed 那段 25 行被反复误报为已删除。）

## 绝对不要做的事

- 不要做教练/用户身份区分（已否决）
- 不要接真实支付、真实短信、微信/QQ 登录（无资质）
- 不要引入 WebSocket（私信用 3 秒轮询）
- 不要引入 Redis / Celery / 微服务 / UI 组件库 / 深色模式
- 不要给动作加配图（只做文字解析）
- 不要把"接入大模型对话"当亮点讲，那是基础项
- `docs/` 在 `.git/info/exclude`，不要提交

## 当前进度

P1（底部 Tab / 首页 / 我的 / 协议页 / PWA）、P2（个人主页 + 社区动态 + 图片上传）已完成并提交。
**下一个任务是 P3，任务书见 `NEXT.md`。**