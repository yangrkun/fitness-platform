"""统一校验「资源属于当前用户」的小工具。

各 router 里散落的 `if obj.user_id != user_id: raise HTTPException(403)` 逐步换成它。
"""

from ..errors import AppError


def assert_owner(db_obj, user_id: int, hide: bool = False) -> None:
    """资源不存在抛 404；不属于该用户默认抛 403，hide=True 时也抛 404（不暴露存在性）。"""
    if db_obj is None:
        raise AppError(404, "资源不存在")
    if db_obj.user_id != user_id:
        if hide:
            raise AppError(404, "资源不存在")
        raise AppError(403, "无权操作")


def assert_project_owner(db, project_id: int, user_id: int):
    """按 project_id 反查项目归属；项目不存在 404，不属于该用户 403。"""
    from ..models import FitnessProject

    project = db.get(FitnessProject, project_id) if project_id else None
    if project is None:
        raise AppError(404, "项目不存在")
    if project.user_id != user_id:
        raise AppError(403, "无权操作")
    return project
