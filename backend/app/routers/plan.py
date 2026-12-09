from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..errors import AppError
from ..exercise_library import EXERCISES
from ..models import User
from ..response import ok
from ..schemas import (
    CheckinRequest,
    PlanCopyRequest,
    PlanGenerateRequest,
    PlanPublishRequest,
)
from ..services.plan_service import (
    build_plan_payload,
    checkin_item,
    copy_plan,
    generate_plan,
    get_current_plan,
    get_market_plan,
    get_project_for_item,
    list_market_plans,
    list_my_plans,
    normalize_week_start,
    publish_plan,
    remove_checkin,
)
from ..services.project_service import get_owned_project

router = APIRouter(prefix="/api/plan", tags=["训练计划"])


@router.get("/exercises", summary="动作库：常见动作的做法与要点")
def exercises(current_user: User = Depends(get_current_user)):
    """前端「怎么做」弹层用；内容静态，按名称匹配。"""

    return ok({"items": EXERCISES}, "查询成功")


@router.post("/generate", summary="生成一周结构化训练计划")
def generate(
    payload: PlanGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    week_start = normalize_week_start(payload.week_start)
    plan = generate_plan(
        db,
        project,
        week_start,
        force=payload.force,
    )
    return ok(build_plan_payload(db, plan), "生成成功")


@router.get("/market", summary="方案市场列表")
def market(
    before_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = list_market_plans(db, before_id=before_id, limit=limit)
    return ok(data, "查询成功")


@router.get("/mine", summary="我的方案（跨项目）")
def mine(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = list_my_plans(db, current_user.id)
    return ok(data, "查询成功")


@router.get("/market/{plan_id}", summary="方案市场详情")
def market_detail(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = get_market_plan(db, plan_id, current_user.id)
    return ok(data, "查询成功")


@router.post("/{plan_id}/publish", summary="发布/下架方案")
def publish(
    plan_id: int,
    payload: PlanPublishRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = publish_plan(db, current_user, plan_id, payload)
    return ok(data, "发布成功" if payload.is_public else "已下架")


@router.post("/{plan_id}/copy", summary="复制方案到我的项目")
def copy(
    plan_id: int,
    payload: PlanCopyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = copy_plan(db, current_user, plan_id, payload)
    return ok(data, "复制成功")


@router.get("/current", summary="获取项目最新训练计划或指定周计划")
def current(
    project_id: int = Query(..., gt=0),
    week_start: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, project_id)
    if week_start is not None and week_start.weekday() != 0:
        raise AppError(400, "week_start 必须是周一")
    plan = get_current_plan(db, project.id, week_start)
    return ok(
        build_plan_payload(db, plan) if plan is not None else None,
        "查询成功",
    )


@router.post("/checkin", summary="完成一个训练动作")
def checkin(
    payload: CheckinRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_for_item(db, current_user.id, payload.item_id)
    return ok(checkin_item(db, project, payload.item_id), "打卡成功")


@router.delete("/checkin", summary="取消一个训练动作打卡")
def uncheckin(
    item_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_for_item(db, current_user.id, item_id)
    return ok(remove_checkin(db, project, item_id), "取消打卡成功")
