from fastapi import APIRouter, Depends, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import AppError
from ..models import User
from ..response import ok
from ..schemas import LoginRequest, RegisterRequest
from ..security import create_access_token, hash_password, verify_password
from ..services import captcha as captcha_service

router = APIRouter(prefix="/api/user", tags=["用户"])

_CAPTCHA_INVALID = "验证码不正确或已过期，请点击图片刷新"


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/register", summary="注册")
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    # 注册恒要求验证码，防机器批量注册
    if not captcha_service.verify_captcha(payload.captcha_id, payload.captcha_code):
        raise AppError(400, _CAPTCHA_INVALID)

    exists = db.query(User.id).filter(User.username == payload.username).first()
    if exists:
        raise AppError(400, "该用户名已存在")

    user = User(
        username=payload.username,
        password=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(400, "该用户名已存在")
    return ok(None, "注册成功")


@router.post("/login", summary="登录")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = _client_ip(request)

    # 懒触发风控：连续失败达到阈值才要求验证码，正常用户不受打扰
    if captcha_service.needs_captcha(payload.username, ip):
        if not payload.captcha_id or not payload.captcha_code:
            raise AppError(428, "连续登录失败次数过多，请输入验证码后再试")
        if not captcha_service.verify_captcha(payload.captcha_id, payload.captcha_code):
            raise AppError(400, _CAPTCHA_INVALID)

    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password):
        count = captcha_service.record_login_failure(payload.username, ip)
        if count >= 3:
            raise AppError(428, f"已连续失败 {count} 次，请输入验证码后再试")
        raise AppError(400, "用户名或密码错误")

    captcha_service.reset_login_failure(payload.username, ip)
    token = create_access_token(user.id, user.username)
    return ok({"token": token}, "登录成功")