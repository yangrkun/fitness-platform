from sqlalchemy.orm import Session

from ..errors import AppError
from ..models import FitnessProject


def get_owned_project(db: Session, user_id: int, project_id: int) -> FitnessProject:
    project = db.get(FitnessProject, project_id)
    if not project or project.user_id != user_id:
        raise AppError(404, "项目不存在或不属于当前用户")
    return project
