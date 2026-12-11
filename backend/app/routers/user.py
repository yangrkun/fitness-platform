import re
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..errors import AppError
from ..models import SmsCode, User, UserProfile
from ..response import ok
from ..schemas import (
    CodeLoginRequest,
    LoginRequest,
    PhoneRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UsernameUpdateRequest,
)
from ..security import create_access_token, hash_password, verify_password
from ..services import captcha as captcha_service
from ..services import profile_service

router = APIRouter(prefix="/api/user", tags=["用户"])

_CAPTCHA_INVALID = "验证码不正确或已过期，请点击图片刷新"
_PHONE_RE = re.compile(r"^1\d{10}$")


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

    if user.disabled:
        raise AppError(403, "账号已被禁用")

    captcha_service.reset_login_failure(payload.username, ip)
    token = create_access_token(user.id, user.username)
    return ok(
        {"token": token, "user_id": user.id, "username": user.username}, "登录成功"
    )


@router.post("/send-code", summary="发送演示验证码")
def send_code(payload: PhoneRequest, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    if not _PHONE_RE.match(phone):
        raise AppError(400, "手机号格式不正确")

    now = datetime.now()
    recent = (
        db.query(SmsCode.id)
        .filter(
            SmsCode.phone == phone,
            SmsCode.create_time > now - timedelta(seconds=60),
        )
        .first()
    )
    if recent:
        raise AppError(429, "发送太频繁，请稍后再试")

    code = f"{secrets.randbelow(1000000):06d}"
    db.add(
        SmsCode(
            phone=phone,
            code=code,
            expire_at=now + timedelta(minutes=5),
            used=False,
            create_time=now,
        )
    )
    db.commit()
    return ok(
        {"code": code, "tip": "演示环境，验证码直接显示"},
        "发送成功",
    )


@router.post("/login-by-code", summary="验证码登录")
def login_by_code(payload: CodeLoginRequest, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    if not _PHONE_RE.match(phone):
        raise AppError(400, "手机号格式不正确")

    record = (
        db.query(SmsCode)
        .filter(SmsCode.phone == phone)
        .order_by(SmsCode.id.desc())
        .first()
    )
    if record is None:
        raise AppError(400, "验证码不正确")
    if record.used:
        raise AppError(400, "验证码已失效")
    if record.expire_at < datetime.now():
        raise AppError(400, "验证码已过期")
    if record.code != payload.code.strip():
        raise AppError(400, "验证码不正确")

    # 先按真手机号找；老账号没 phone 就回退按 u+后6位 找；都没有才注册
    user = db.query(User).filter(User.phone == phone).first()
    if user is None:
        candidate = db.query(User).filter(User.username == f"u{phone[-6:]}").first()
        if candidate is not None and candidate.phone in (None, phone):
            user = candidate
            if candidate.phone is None:
                # 老规则注册的账号，第一次用手机号登录就把手机号补上
                candidate.phone = phone
    if user is None:
        base = f"u{phone[-6:]}"
        username = base
        serial = 1
        # 后 6 位撞了（不同手机号）就加后缀，不能再错登进别人的账号
        while db.query(User.id).filter(User.username == username).first():
            serial += 1
            username = f"{base}_{serial}"
        user = User(
            username=username,
            phone=phone,
            password=hash_password(secrets.token_urlsafe(24)),
        )
        db.add(user)
        db.flush()
        profile_service.ensure_profile(db, user)

    if user.disabled:
        raise AppError(403, "账号已被禁用")

    record.used = True
    db.commit()

    token = create_access_token(user.id, user.username)
    return ok(
        {"token": token, "user_id": user.id, "username": user.username},
        "登录成功",
    )


@router.get("/profile", summary="我的主页资料")
def my_profile(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(profile_service.build_profile(db, user, user), "查询成功")


@router.put("/profile", summary="修改主页资料")
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    avatar = payload.avatar
    if avatar and not (avatar.startswith("/api/uploads/") or avatar.startswith("/demo/")):
        raise AppError(400, "头像地址不合法，请重新上传")
    data = profile_service.update_profile(
        db, user, payload.nickname, payload.bio, avatar
    )
    return ok(data, "已保存")


@router.put("/username", summary="修改我的 ID")
def update_username(
    payload: UsernameUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.password, user.password):
        raise AppError(400, "密码不正确")

    new_name = payload.username.strip()
    if new_name == user.username:
        return ok({"username": user.username}, "ID 没有变化")

    taken = db.query(User.id).filter(User.username == new_name).first()
    if taken:
        raise AppError(400, "这个 ID 已经被占用了，换一个试试")

    user.username = new_name
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(400, "这个 ID 已经被占用了，换一个试试")

    return ok({"username": user.username}, "ID 已更新")


@router.get("/search", summary="搜索用户")
def search_users(
    keyword: str = Query(default="", max_length=20),
    limit: int = Query(default=10, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    keyword = keyword.strip()
    if not keyword:
        raise AppError(400, "请输入要搜索的用户")

    like = f"%{keyword}%"
    rows = (
        db.query(User, UserProfile)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .filter(User.id != current_user.id)
        .filter(or_(User.username.like(like), UserProfile.nickname.like(like)))
        .all()
    )

    lower = keyword.lower()

    def rank(row) -> tuple[int, int]:
        user, profile = row
        nickname = (profile.nickname if profile else "") or user.username
        if user.username.lower() == lower:
            return (0, user.id)
        if user.username.lower().startswith(lower):
            return (1, user.id)
        if nickname.lower().startswith(lower):
            return (2, user.id)
        return (3, user.id)

    rows.sort(key=rank)
    items = [
        {
            "id": user.id,
            "username": user.username,
            "nickname": (profile.nickname if profile else "") or user.username,
            "avatar": (profile.avatar if profile else "") or "",
            "bio": (profile.bio if profile else "") or "",
        }
        for user, profile in rows[:limit]
    ]
    return ok({"items": items}, "查询成功")


@router.get("/{user_id}/profile", summary="他人主页")
def user_profile(
    user_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise AppError(404, "用户不存在")
    return ok(profile_service.build_profile(db, target, user), "查询成功")