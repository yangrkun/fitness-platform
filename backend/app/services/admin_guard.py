"""后台鉴权：普通用户和已禁用用户都不能进入管理接口。"""

from fastapi import Depends

from ..deps import get_current_user
from ..errors import AppError
from ..models import User


def get_admin_user(user: User = Depends(get_current_user)) -> User:
    if user.disabled:
        raise AppError(403, "账号已被禁用")
    if not user.is_admin:
        raise AppError(403, "无权限访问后台")
    return user
