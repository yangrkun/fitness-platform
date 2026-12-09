"""统一校验「资源属于当前用户」的小工具。

各 router 里散落的 `if obj.user_id != user_id: raise HTTPException(403)` 逐步换成它。
"""

from fastapi import HTTPException


def assert_owner(db_obj, user_id: int) -> None:
    """资源不存在抛 404；存在但不属于该用户抛 403。"""
    if db_obj is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    if db_obj.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权操作")


def assert_project_owner(db, project_id: int, user_id: int):
    """按 project_id 反查项目归属；项目不存在 404，不属于该用户 403。"""
    from ..models import FitnessProject

    project = db.get(FitnessProject, project_id) if project_id else None
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权操作")
    return project
