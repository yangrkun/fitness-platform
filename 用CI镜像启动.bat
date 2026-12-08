@echo off
chcp 65001 >nul
title 燃动 FitCoach - CI 镜像启动
echo ============================================
echo   用 CI 构建好的镜像启动项目（不本地编译）
echo ============================================
echo.
echo [1/2] 拉取 GHCR 上的最新镜像...
wsl -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose -f docker-compose.yml -f docker-compose.image.yml pull"
echo.
echo [2/2] 启动容器...
wsl -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/Users/Lenovo/fitness-platform && docker compose -f docker-compose.yml -f docker-compose.image.yml up -d"
echo.
echo 打开页面 http://localhost:8081 （账号 demo / FitDemo2026!）
start "" http://localhost:8081
echo.
echo 完成。窗口可以关掉，容器在后台继续跑。
pause