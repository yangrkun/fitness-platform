from fastapi import Depends, Header
from sqlalchemy.orm import Session

from .database import get_db
from .errors import AppError
from .models import User
from .security import decode_access_token


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(401, "未登录或登录已失效")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise AppError(401, "未登录或登录已失效")

    payload = decode_access_token(token)
    if not payload:
        raise AppError(401, "登录已失效，请重新登录")

    try:
        user_id = int(payload.get("sub", ""))
    except (TypeError, ValueError):
        raise AppError(401, "登录已失效，请重新登录")

    user = db.get(User, user_id)
    if not user:
        raise AppError(401, "登录已失效，请重新登录")
    return user
