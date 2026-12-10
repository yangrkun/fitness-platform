import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .database import Base, engine
from .errors import AppError
from .response import ok
from .routers import (
    admin,
    booking,
    captcha,
    chat,
    fitness_project,
    llm,
    plan,
    post,
    social,
    upload,
    user,
)
from .services.rag import seed_knowledge

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("fitness")


def wait_for_db(retries: int = 30, delay: int = 2) -> None:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            logger.info("数据库连接成功")
            return
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt == 1 or attempt % 5 == 0:
                logger.warning("等待数据库就绪（%s/%s）：%s", attempt, retries, exc)
            time.sleep(delay)
    raise RuntimeError(f"无法连接数据库，请检查 DATABASE_URL：{last_error}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    wait_for_db()
    Base.metadata.create_all(bind=engine)

    if settings.jwt_secret == "please-change-this-jwt-secret":
        logger.warning("当前 JWT_SECRET 为默认值，上线前请务必修改！")

    if settings.rag_auto_seed:
        if settings.embedding_configured:
            try:
                total = seed_knowledge()
                logger.info("RAG 知识库就绪，共 %s 个片段", total)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "RAG 自动初始化跳过（不影响服务启动，可稍后手动执行 init_rag）：%s", exc
                )
        else:
            logger.info("未配置 Embedding 服务，跳过 RAG 自动初始化")

    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="燃动 FitCoach 原型演示后端：账号、健身项目、RAG + 大模型对话。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

FIELD_LABELS = {
    "username": "用户名",
    "password": "密码",
    "project_name": "项目名称",
    "goal": "健身目标",
    "height": "身高",
    "weight": "体重",
    "age": "年龄",
    "gender": "性别",
    "fit_level": "健身基础",
    "injury": "伤病情况",
    "equipment": "可用器械",
    "week_train_days": "每周训练天数",
    "diet_taboo": "饮食忌口",
    "project_id": "项目 ID",
    "week_start": "周起始日期",
    "item_id": "动作 ID",
    "user_message": "消息内容",
    "post_id": "动态 ID",
    "content": "内容",
    "images": "图片",
    "nickname": "昵称",
    "avatar": "头像",
    "bio": "简介",
    "place_id": "场馆",
    "place_name": "场馆名称",
    "place_address": "场馆地址",
    "place_lng": "经度",
    "place_lat": "纬度",
    "booking_time": "预约时间",
    "remark": "备注",
}


def _validation_message(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "参数错误"

    first = errors[0]
    location = [
        str(item)
        for item in first.get("loc", ())
        if item not in ("body", "query", "path")
    ]
    field = location[-1] if location else ""
    label = FIELD_LABELS.get(field, "")
    message = str(first.get("msg", "参数错误")).replace("Value error, ", "")

    if message == "Field required":
        message = "不能为空"
    elif message.startswith("String should have at least"):
        message = "内容过短"
    elif message.startswith("String should have at most"):
        message = "内容过长"
    elif "valid integer" in message:
        message = "需为整数"
    elif "valid number" in message:
        message = "需为数字"
    elif "greater than or equal to" in message:
        message = "数值超出允许范围"
    elif "less than or equal to" in message:
        message = "数值超出允许范围"

    if field == "project_name" and message == "不能为空":
        return "项目名称不能为空"

    return f"{label}：{message}" if label else message


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.code,
        content={"code": exc.code, "msg": exc.msg, "data": None},
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"code": 400, "msg": _validation_message(exc), "data": None},
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(request: Request, exc: StarletteHTTPException):
    message = exc.detail if isinstance(exc.detail, str) else "请求失败"
    if exc.status_code == 404:
        message = "资源不存在"
    elif exc.status_code == 405:
        message = "请求方法不被允许"
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.status_code, "msg": message, "data": None},
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.exception("未处理异常：%s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"code": 500, "msg": "服务内部异常，请稍后重试", "data": None},
    )


@app.get("/api/health", tags=["系统"])
def health():
    return ok({"status": "ok", "app": settings.app_name})


app.include_router(user.router)
app.include_router(captcha.router)
app.include_router(fitness_project.router)
app.include_router(chat.router)
app.include_router(plan.router)
app.include_router(llm.router)
app.include_router(post.router)
app.include_router(social.router)
app.include_router(booking.router)
app.include_router(admin.router)
app.include_router(upload.router)

# 动态配图落在本地磁盘，Docker 里由 compose 挂 volume 持久化。
UPLOAD_DIR = Path(settings.upload_dir)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/api/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
