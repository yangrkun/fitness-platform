from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import ChatHistory, FitnessProject, User
from ..response import ok
from ..schemas import ProjectPayload, ProjectUpdateRequest
from ..services.chat_service import build_welcome_message
from ..services.project_service import get_owned_project
from ..services.prompt_builder import build_system_prompt
from ..utils import fmt_dt

router = APIRouter(prefix="/api/fitness-project", tags=["健身项目"])


def _project_detail(project: FitnessProject) -> dict:
    return {
        "id": project.id,
        "user_id": project.user_id,
        "project_name": project.project_name,
        "goal": project.goal,
        "height": project.height,
        "weight": project.weight,
        "age": project.age,
        "gender": project.gender,
        "fit_level": project.fit_level,
        "injury": project.injury,
        "equipment": project.equipment,
        "week_train_days": project.week_train_days,
        "diet_taboo": project.diet_taboo,
        "system_prompt": project.system_prompt,
        "create_time": fmt_dt(project.create_time),
    }


@router.get("/list", summary="获取当前用户的项目列表")
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    projects = (
        db.query(FitnessProject)
        .filter(FitnessProject.user_id == current_user.id)
        .order_by(FitnessProject.create_time.desc(), FitnessProject.id.desc())
        .all()
    )
    data = [
        {
            "id": project.id,
            "project_name": project.project_name,
            "goal": project.goal,
            "create_time": fmt_dt(project.create_time),
        }
        for project in projects
    ]
    return ok(data, "查询成功")


@router.post("/create", summary="创建健身项目")
def create_project(
    payload: ProjectPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payload_dict = payload.model_dump()
    system_prompt = build_system_prompt(payload_dict)

    project = FitnessProject(
        user_id=current_user.id,
        system_prompt=system_prompt,
        **payload_dict,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    # 自动生成欢迎开场白并写入对话记录；LLM 异常时会写入兜底文案。
    welcome = build_welcome_message(project)
    db.add(ChatHistory(project_id=project.id, role="assistant", content=welcome))
    db.commit()

    return ok({"project_id": project.id}, "项目创建成功")


@router.get("/{project_id}", summary="获取项目详情")
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, project_id)
    return ok(_project_detail(project), "查询成功")


@router.put("/{project_id}", summary="修改项目")
def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, project_id)
    payload_dict = payload.model_dump()

    for field, value in payload_dict.items():
        setattr(project, field, value)
    project.system_prompt = build_system_prompt(payload_dict)

    db.commit()
    return ok(None, "修改成功")


@router.delete("/{project_id}", summary="删除项目")
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, project_id)

    # 级联删除：项目本身 + 该项目下的全部对话记录。
    db.query(ChatHistory).filter(ChatHistory.project_id == project.id).delete(
        synchronize_session=False
    )
    db.delete(project)
    db.commit()
    return ok(None, "删除成功")
