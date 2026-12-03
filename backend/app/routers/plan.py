from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..response import ok
from ..schemas import PlanGenerateRequest, build_plan_response
from ..services.plan_service import (
    generate_plan,
    get_current_plan,
    normalize_week_start,
)
from ..services.project_service import get_owned_project

router = APIRouter(prefix="/api/plan", tags=["训练计划"])


@router.post("/generate", summary="生成一周结构化训练计划")
def generate(
    payload: PlanGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    week_start = normalize_week_start(payload.week_start)
    plan = generate_plan(db, project, week_start)
    return ok(build_plan_response(plan), "生成成功")


@router.get("/current", summary="获取项目最新训练计划")
def current(
    project_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, project_id)
    plan = get_current_plan(db, project.id)
    return ok(build_plan_response(plan) if plan is not None else None, "查询成功")
