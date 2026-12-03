from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import AppError
from ..models import User
from ..response import ok
from ..schemas import LoginRequest, RegisterRequest
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/user", tags=["用户"])


@router.post("/register", summary="注册")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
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
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password):
        raise AppError(400, "用户名或密码错误")

    token = create_access_token(user.id, user.username)
    return ok({"token": token}, "登录成功")
