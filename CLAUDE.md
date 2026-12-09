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