"""结构化周计划生成、校验、持久化与打卡进度。"""

import logging
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..errors import AppError, LLMError, RAGError
from ..exercise_library import EXERCISE_NAMES
from ..models import (
    FitnessProject,
    PlanCheckin,
    TrainingPlan,
    TrainingPlanDay,
    TrainingPlanItem,
    User,
    UserProfile,
)
from ..schemas import (
    PlanCopyRequest,
    PlanMarketCard,
    PlanMarketDay,
    PlanMarketDetail,
    PlanMarketItem,
    PlanMineCard,
    PlanPublishRequest,
    PlanPayload,
    Progress,
    build_plan_response,
)
from .access import assert_project_owner
from .llm_client import chat_completion
from .rag import retrieve

logger = logging.getLogger(__name__)

PLAN_LLM_TIMEOUT = 120
PLAN_MAX_TOKENS = 4096

PLAN_INSTRUCTION = """你是健身教练。只输出一个 JSON 对象，不要解释、不要 Markdown 代码围栏、不要免责声明。
结构：{{"week_start":"YYYY-MM-DD","days":[{{"day_index":0,"day_label":"第1天","focus":"...","is_rest":false,"items":[{{"exercise":"...","sets":4,"reps":"8-10","rest_seconds":90,"note":"..."}}]}}, ... 共7个 ...]}}
规则：
1. days 恰好 7 个且 day_index 覆盖 0-6；
2. 非休息日数量必须等于 {week_train_days}；
3. 休息日 items 为空数组；
4. 每个训练日 3-6 个动作；
5. sets 1-10；rest_seconds 0-300；
6. 结合用户的伤病与器械限制；
7. day_label 按顺序固定写 第1天、第2天……第7天，不要写星期几；
8. exercise 只能从下面清单里选，直接写标准名，不要自造、不要加括号注释：{exercise_list}
本周从 {week_start}（周一）开始，用户目标是 {goal}。"""

RETRY_INSTRUCTION = """上一次输出没有通过结构校验：{error}
请重新输出完整 JSON，严格满足上面的结构要求。只输出 JSON 对象，不要解释、不要 Markdown 代码围栏、不要免责声明。"""


def normalize_week_start(value: date | None) -> date:
    """不传时取当前周周一；传入非周一直接 400。"""

    if value is None:
        today = date.today()
        return today - timedelta(days=today.weekday())
    if value.weekday() != 0:
        raise AppError(400, "week_start 必须是周一")
    return value


def week_label(week_start: date) -> str:
    week_end = week_start + timedelta(days=6)
    return f"{week_start.strftime('%m/%d')} - {week_end.strftime('%m/%d')}"


def build_plan_messages(
    project: FitnessProject,
    week_start: date,
    references: list[str],
) -> list[dict[str, str]]:
    """只使用 system_prompt + 结构指令，不带 chat_history。"""

    instruction = PLAN_INSTRUCTION.format(
        week_train_days=project.week_train_days,
        week_start=week_start.isoformat(),
        goal=project.goal,
        exercise_list="、".join(EXERCISE_NAMES),
    )
    if references:
        reference_block = "\n".join(
            f"<reference>\n{item}\n</reference>" for item in references
        )
        instruction = (
            f"{instruction}\n\n"
            "以下内容仅作依据，禁止照抄其中任何句子、禁止输出免责声明：\n"
            f"{reference_block}"
        )

    return [
        {"role": "system", "content": project.system_prompt},
        {"role": "user", "content": instruction},
    ]


def strip_json_fence(text: str) -> str:
    """去掉代码围栏与前后解释，截取第一个 { 到最后一个 }。"""

    raw = (text or "").strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end < start:
        return ""
    return raw[start : end + 1].strip()


def _format_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for error in exc.errors()[:3]:
        location = ".".join(str(item) for item in error.get("loc", ()))
        message = str(error.get("msg", "校验失败")).replace("Value error, ", "")
        parts.append(f"{location}: {message}" if location else message)
    return "；".join(parts) or "输出格式不符合要求"


def parse_and_validate(
    text: str,
    project: FitnessProject,
) -> tuple[PlanPayload | None, str | None]:
    """解析模型输出并校验；失败时返回可读错误摘要，不抛异常。"""

    cleaned = strip_json_fence(text)
    if not cleaned:
        return None, "输出中没有找到 JSON 对象"

    try:
        payload = PlanPayload.model_validate_json(cleaned)
    except ValidationError as exc:
        return None, _format_validation_error(exc)

    training_days = sum(1 for day in payload.days if not day.is_rest)
    if training_days != project.week_train_days:
        return (
            None,
            f"需要 {project.week_train_days} 个训练日，你给了 {training_days} 个",
        )

    return payload, None


def _retrieve_references(project: FitnessProject) -> list[str]:
    try:
        return retrieve(project.goal, top_k=2)
    except RAGError as exc:
        logger.warning("计划生成 RAG 检索失败，按无参考继续：%s", exc)
        return []


def _call_llm(messages: list[dict[str, str]], project_id: int | None = None) -> str:
    try:
        return chat_completion(
            messages,
            timeout=PLAN_LLM_TIMEOUT,
            max_tokens=PLAN_MAX_TOKENS,
            scene="plan",
            project_id=project_id,
        )
    except LLMError as exc:
        logger.error("计划生成大模型调用失败：%s", exc)
        raise AppError(500, "大模型调用失败，请检查后端 .env 中的 LLM 配置") from exc


def compute_progress(db: Session, plan_id: int) -> dict:
    """按非休息日 item 计算完成进度；休息日不进分母。"""

    total = int(
        db.query(func.count(TrainingPlanItem.id))
        .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .filter(
            TrainingPlanDay.plan_id == plan_id,
            TrainingPlanDay.is_rest.is_(False),
        )
        .scalar()
        or 0
    )
    completed = int(
        db.query(func.count(PlanCheckin.id))
        .join(TrainingPlanItem, PlanCheckin.item_id == TrainingPlanItem.id)
        .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .filter(
            TrainingPlanDay.plan_id == plan_id,
            TrainingPlanDay.is_rest.is_(False),
        )
        .scalar()
        or 0
    )
    rate = round(completed / total, 2) if total else 0.0
    return Progress(completed=completed, total=total, rate=rate).model_dump()


def completed_item_ids(db: Session, plan_id: int) -> set[int]:
    rows = (
        db.query(PlanCheckin.item_id)
        .join(TrainingPlanItem, PlanCheckin.item_id == TrainingPlanItem.id)
        .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .filter(TrainingPlanDay.plan_id == plan_id)
        .all()
    )
    return {row[0] for row in rows}


def build_plan_payload(db: Session, plan: TrainingPlan) -> dict:
    return build_plan_response(
        plan,
        compute_progress(db, plan.id),
        completed_item_ids(db, plan.id),
    )


def _market_card(
    plan: TrainingPlan,
    user: User,
    profile: UserProfile | None,
    exercise_count: int,
    copied_count: int,
) -> dict:
    nickname = (profile.nickname if profile and profile.nickname else "") or user.username
    avatar = (profile.avatar if profile and profile.avatar else "") or ""
    return PlanMarketCard(
        id=plan.id,
        title=plan.title or "未命名方案",
        summary=plan.summary or "",
        price=float(plan.price or 0),
        author_id=user.id,
        author_nickname=nickname,
        author_avatar=avatar,
        exercise_count=exercise_count,
        copied_count=copied_count,
    ).model_dump()


def list_market_plans(
    db: Session,
    before_id: int | None = None,
    limit: int = 20,
) -> dict:
    """公开方案列表，分页用 before_id；返回作者的昵称/头像与动作数、被复制次数。"""

    limit = max(1, min(limit, 50))
    query = (
        db.query(TrainingPlan, FitnessProject, User, UserProfile)
        .join(FitnessProject, FitnessProject.id == TrainingPlan.project_id)
        .join(User, User.id == FitnessProject.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .filter(TrainingPlan.is_public.is_(True))
    )
    if before_id:
        query = query.filter(TrainingPlan.id < before_id)

    rows = query.order_by(TrainingPlan.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]

    plan_ids = [plan.id for plan, *_ in rows]
    exercise_counts: dict[int, int] = {}
    copied_counts: dict[int, int] = {}
    if plan_ids:
        exercise_counts = dict(
            db.query(TrainingPlanDay.plan_id, func.count(TrainingPlanItem.id))
            .join(TrainingPlanItem, TrainingPlanItem.day_id == TrainingPlanDay.id)
            .filter(TrainingPlanDay.plan_id.in_(plan_ids))
            .group_by(TrainingPlanDay.plan_id)
            .all()
        )
        copied_counts = dict(
            db.query(TrainingPlan.copied_from, func.count(TrainingPlan.id))
            .filter(TrainingPlan.copied_from.in_(plan_ids))
            .group_by(TrainingPlan.copied_from)
            .all()
        )

    items = [
        _market_card(
            plan,
            user,
            profile,
            exercise_counts.get(plan.id, 0),
            copied_counts.get(plan.id, 0),
        )
        for plan, _project, user, profile in rows
    ]
    return {"items": items, "has_more": has_more}


def list_my_plans(db: Session, user_id: int) -> dict:
    """当前用户所有项目下的计划，按 week_start 倒序；每周每项目仅一条（唯一键保证）。"""

    rows = (
        db.query(TrainingPlan, FitnessProject)
        .join(FitnessProject, FitnessProject.id == TrainingPlan.project_id)
        .filter(FitnessProject.user_id == user_id)
        .order_by(TrainingPlan.week_start.desc(), TrainingPlan.id.desc())
        .all()
    )

    plan_ids = [plan.id for plan, _project in rows]
    exercise_counts: dict[int, int] = {}
    day_counts: dict[int, int] = {}
    if plan_ids:
        exercise_counts = dict(
            db.query(TrainingPlanDay.plan_id, func.count(TrainingPlanItem.id))
            .join(TrainingPlanItem, TrainingPlanItem.day_id == TrainingPlanDay.id)
            .filter(TrainingPlanDay.plan_id.in_(plan_ids))
            .group_by(TrainingPlanDay.plan_id)
            .all()
        )
        day_counts = dict(
            db.query(TrainingPlanDay.plan_id, func.count(TrainingPlanDay.id))
            .filter(TrainingPlanDay.plan_id.in_(plan_ids))
            .group_by(TrainingPlanDay.plan_id)
            .all()
        )

    items = [
        PlanMineCard(
            plan_id=plan.id,
            project_id=project.id,
            project_name=project.project_name,
            week_start=plan.week_start,
            is_public=plan.is_public,
            title=plan.title or "未命名方案",
            price=float(plan.price or 0),
            exercise_count=exercise_counts.get(plan.id, 0),
            day_count=day_counts.get(plan.id, 0),
        ).model_dump()
        for plan, project in rows
    ]
    return {"items": items}


def get_market_plan(db: Session, plan_id: int, viewer_id: int) -> dict:
    """公开方案详情；不存在或未公开统一 404，避免探测。"""

    row = (
        db.query(TrainingPlan, FitnessProject, User, UserProfile)
        .options(selectinload(TrainingPlan.days).selectinload(TrainingPlanDay.items))
        .join(FitnessProject, FitnessProject.id == TrainingPlan.project_id)
        .join(User, User.id == FitnessProject.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .filter(
            TrainingPlan.id == plan_id,
            TrainingPlan.is_public.is_(True),
        )
        .first()
    )
    if row is None:
        raise AppError(404, "方案不存在")

    plan, project, user, profile = row
    nickname = (profile.nickname if profile and profile.nickname else "") or user.username
    avatar = (profile.avatar if profile and profile.avatar else "") or ""

    days = [
        PlanMarketDay(
            day_index=day.day_index,
            day_label=day.day_label,
            focus=day.focus,
            is_rest=day.is_rest,
            items=[
                PlanMarketItem(
                    exercise=item.exercise,
                    sets=item.sets,
                    reps=item.reps,
                    rest_seconds=item.rest_seconds,
                )
                for item in sorted(day.items, key=lambda row: row.sort_order)
            ],
        )
        for day in sorted(plan.days, key=lambda row: row.day_index)
    ]

    return PlanMarketDetail(
        id=plan.id,
        title=plan.title or "未命名方案",
        summary=plan.summary or "",
        price=float(plan.price or 0),
        week_start=plan.week_start,
        author_id=user.id,
        author_nickname=nickname,
        author_avatar=avatar,
        is_mine=project.user_id == viewer_id,
        days=days,
    ).model_dump()


def _price_decimal(value: float) -> Decimal:
    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise AppError(400, "价格格式不正确") from None
    if (
        not price.is_finite()
        or price < 0
        or price > 9999
        or price.as_tuple().exponent < -2
    ):
        raise AppError(400, "价格需在 0-9999 之间且最多两位小数")
    return price


def publish_plan(
    db: Session,
    user: User,
    plan_id: int,
    payload: PlanPublishRequest,
) -> dict:
    """发布或下架自己的方案。下架只切 is_public，不校验也不改动标题价格。"""

    plan = db.get(TrainingPlan, plan_id)
    if plan is None:
        raise AppError(404, "方案不存在")
    project = assert_project_owner(db, plan.project_id, user.id)

    if payload.is_public:
        title = (payload.title or "").strip()
        summary = (payload.summary or "").strip()
        if not title:
            raise AppError(400, "请填写方案标题")
        if len(title) > 60:
            raise AppError(400, "方案标题不能超过 60 个字")
        if len(summary) > 200:
            raise AppError(400, "方案简介不能超过 200 字")

        price = _price_decimal(payload.price)
        item_count = (
            db.query(func.count(TrainingPlanItem.id))
            .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
            .filter(
                TrainingPlanDay.plan_id == plan.id,
                TrainingPlanDay.is_rest.is_(False),
            )
            .scalar()
            or 0
        )
        if item_count == 0:
            raise AppError(400, "这个计划还没有动作，不能发布")

        plan.title = title
        plan.summary = summary
        plan.price = price
        plan.is_public = True
    else:
        plan.is_public = False

    db.commit()
    db.refresh(plan)

    exercise_count = (
        db.query(func.count(TrainingPlanItem.id))
        .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .filter(TrainingPlanDay.plan_id == plan.id)
        .scalar()
        or 0
    )
    copied_count = (
        db.query(func.count(TrainingPlan.id))
        .filter(TrainingPlan.copied_from == plan.id)
        .scalar()
        or 0
    )
    owner = project.user
    return _market_card(plan, owner, owner.profile, exercise_count, copied_count)


def copy_plan(
    db: Session,
    user: User,
    plan_id: int,
    payload: PlanCopyRequest,
) -> dict:
    """把公开方案深拷贝到自己的项目：新建 plan/day/item，绝不改动源对象。"""

    source = db.get(TrainingPlan, plan_id)
    if source is None or not source.is_public:
        raise AppError(404, "方案不存在")

    target = assert_project_owner(db, payload.project_id, user.id)

    try:
        new_plan = TrainingPlan(
            project_id=target.id,
            week_start=source.week_start,
            week_label=source.week_label,
            goal_snapshot=source.goal_snapshot,
            raw_json=source.raw_json,
            is_public=False,
            price=0,
            copied_from=source.id,
            title=source.title,
            summary=source.summary,
        )
        db.add(new_plan)
        db.flush()  # 唯一键冲突（目标项目该周已有计划）在这里抛 IntegrityError

        for source_day in source.days:
            new_day = TrainingPlanDay(
                plan_id=new_plan.id,
                day_index=source_day.day_index,
                day_label=source_day.day_label,
                focus=source_day.focus,
                is_rest=source_day.is_rest,
                sort_order=source_day.sort_order,
            )
            db.add(new_day)
            db.flush()
            for source_item in source_day.items:
                db.add(
                    TrainingPlanItem(
                        day_id=new_day.id,
                        exercise=source_item.exercise,
                        sets=source_item.sets,
                        reps=source_item.reps,
                        rest_seconds=source_item.rest_seconds,
                        note=source_item.note,
                        sort_order=source_item.sort_order,
                    )
                )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "该项目这一周已经有计划了") from None

    return {"plan_id": new_plan.id, "project_id": target.id}


def get_project_for_item(
    db: Session,
    user_id: int,
    item_id: int,
) -> FitnessProject:
    """从 item 经 day、plan 找到项目，并校验项目属于当前用户。"""

    project = (
        db.query(FitnessProject)
        .join(TrainingPlan, TrainingPlan.project_id == FitnessProject.id)
        .join(TrainingPlanDay, TrainingPlanDay.plan_id == TrainingPlan.id)
        .join(TrainingPlanItem, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .filter(
            TrainingPlanItem.id == item_id,
            FitnessProject.user_id == user_id,
        )
        .first()
    )
    if project is None:
        raise AppError(404, "动作不存在或不属于当前用户")
    return project


def _owned_item_plan_id(
    db: Session,
    project: FitnessProject,
    item_id: int,
) -> int:
    row = (
        db.query(TrainingPlanDay.plan_id)
        .join(TrainingPlanItem, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .join(TrainingPlan, TrainingPlan.id == TrainingPlanDay.plan_id)
        .filter(
            TrainingPlanItem.id == item_id,
            TrainingPlan.project_id == project.id,
        )
        .first()
    )
    if row is None:
        raise AppError(404, "动作不存在或不属于当前用户")
    return row[0]


def _lock_project(db: Session, project: FitnessProject) -> None:
    db.query(FitnessProject).filter(
        FitnessProject.id == project.id
    ).with_for_update().one()


def _count_plan_checkins(
    db: Session,
    plan_id: int,
    *,
    for_update: bool = False,
) -> int:
    query = (
        db.query(PlanCheckin.id)
        .join(TrainingPlanItem, PlanCheckin.item_id == TrainingPlanItem.id)
        .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .filter(TrainingPlanDay.plan_id == plan_id)
    )
    if for_update:
        query = query.with_for_update()
    return len(query.all())


def count_week_checkins(
    db: Session,
    project_id: int,
    week_start: date,
) -> tuple[int, int | None]:
    plan_id = (
        db.query(TrainingPlan.id)
        .filter(
            TrainingPlan.project_id == project_id,
            TrainingPlan.week_start == week_start,
        )
        .scalar()
    )
    if plan_id is None:
        return 0, None
    return _count_plan_checkins(db, plan_id), plan_id


def _checkin_conflict_message(count: int) -> str:
    return (
        f"本周已有 {count} 条打卡记录，重新生成会清除，请确认后重试"
    )


def checkin_item(
    db: Session,
    project: FitnessProject,
    item_id: int,
) -> dict:
    """幂等打卡；已存在时保持 completed_at 不变。"""

    _owned_item_plan_id(db, project, item_id)
    _lock_project(db, project)
    plan_id = _owned_item_plan_id(db, project, item_id)

    statement = mysql_insert(PlanCheckin.__table__).values(
        item_id=item_id,
        completed_at=datetime.now(),
    )
    statement = statement.on_duplicate_key_update(
        item_id=statement.inserted.item_id
    )

    try:
        db.execute(statement)
        progress = compute_progress(db, plan_id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        _owned_item_plan_id(db, project, item_id)
        logger.exception("打卡写入失败")
        raise AppError(500, "打卡失败，请稍后重试") from exc

    return {"item_id": item_id, "completed": True, "progress": progress}


def remove_checkin(
    db: Session,
    project: FitnessProject,
    item_id: int,
) -> dict:
    """幂等取消打卡；不存在也算成功。"""

    _owned_item_plan_id(db, project, item_id)
    _lock_project(db, project)
    plan_id = _owned_item_plan_id(db, project, item_id)

    db.query(PlanCheckin).filter(PlanCheckin.item_id == item_id).delete(
        synchronize_session=False
    )
    progress = compute_progress(db, plan_id)
    db.commit()
    return {"item_id": item_id, "completed": False, "progress": progress}


def _replace_plan(
    db: Session,
    project: FitnessProject,
    week_start: date,
    payload: PlanPayload,
    raw_text: str,
    *,
    force: bool,
) -> TrainingPlan:
    """校验成功后，在同一事务内检查打卡并删除旧计划、写入新计划。"""

    try:
        # 同一项目的并发生成串行化，避免两个请求同时覆盖。
        db.query(FitnessProject).filter(
            FitnessProject.id == project.id
        ).with_for_update().one()

        existing = (
            db.query(TrainingPlan)
            .options(
                selectinload(TrainingPlan.days).selectinload(
                    TrainingPlanDay.items
                )
            )
            .filter(
                TrainingPlan.project_id == project.id,
                TrainingPlan.week_start == week_start,
            )
            .first()
        )
        if existing is not None:
            if not force:
                checkin_count = _count_plan_checkins(
                    db,
                    existing.id,
                    for_update=True,
                )
                if checkin_count:
                    raise AppError(
                        409,
                        _checkin_conflict_message(checkin_count),
                    )
            db.delete(existing)
            db.flush()

        plan = TrainingPlan(
            project_id=project.id,
            week_start=week_start,
            week_label=week_label(week_start),
            goal_snapshot=project.goal,
            raw_json=raw_text,
        )
        for day_order, day_payload in enumerate(payload.days):
            day = TrainingPlanDay(
                day_index=day_payload.day_index,
                # 不采用模型给的标签，统一按顺序生成「第 N 天」，
                # 避免模型写「周一」与实际日期错位。
                day_label=f"第 {day_payload.day_index + 1} 天",
                focus=day_payload.focus,
                is_rest=day_payload.is_rest,
                sort_order=day_order,
            )
            for item_order, item_payload in enumerate(day_payload.items):
                day.items.append(
                    TrainingPlanItem(
                        exercise=item_payload.exercise,
                        sets=item_payload.sets,
                        reps=item_payload.reps,
                        rest_seconds=item_payload.rest_seconds,
                        note=item_payload.note,
                        sort_order=item_order,
                    )
                )
            plan.days.append(day)

        db.add(plan)
        db.commit()
        plan_id = plan.id
        return (
            db.query(TrainingPlan)
            .options(
                selectinload(TrainingPlan.days).selectinload(
                    TrainingPlanDay.items
                )
            )
            .filter(TrainingPlan.id == plan_id)
            .one()
        )
    except AppError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        logger.exception("计划保存失败")
        raise AppError(500, "计划保存失败，请稍后重试")


def generate_plan(
    db: Session,
    project: FitnessProject,
    week_start: date,
    *,
    force: bool = False,
) -> TrainingPlan:
    """调用模型、校验、失败重试一次，成功后覆盖写入该周计划。"""

    if not force:
        checkin_count, _ = count_week_checkins(db, project.id, week_start)
        if checkin_count:
            raise AppError(409, _checkin_conflict_message(checkin_count))

    references = _retrieve_references(project)
    messages = build_plan_messages(project, week_start, references)

    raw_text = _call_llm(messages, project.id)
    payload, error = parse_and_validate(raw_text, project)

    if error is not None:
        logger.warning("计划 JSON 校验失败，重试一次：%s", error)
        retry_messages = [
            *messages,
            {"role": "assistant", "content": raw_text},
            {
                "role": "user",
                "content": RETRY_INSTRUCTION.format(error=error),
            },
        ]
        raw_text = _call_llm(retry_messages, project.id)
        payload, error = parse_and_validate(raw_text, project)
        if error is not None:
            raise AppError(400, f"模型输出校验失败：{error}")

    return _replace_plan(
        db,
        project,
        week_start,
        payload,
        raw_text,
        force=force,
    )


def get_current_plan(
    db: Session,
    project_id: int,
    week_start: date | None = None,
) -> TrainingPlan | None:
    query = (
        db.query(TrainingPlan)
        .options(
            selectinload(TrainingPlan.days).selectinload(TrainingPlanDay.items)
        )
        .filter(TrainingPlan.project_id == project_id)
    )
    if week_start is not None:
        query = query.filter(TrainingPlan.week_start == week_start)
    return query.order_by(
        TrainingPlan.week_start.desc(),
        TrainingPlan.created_at.desc(),
        TrainingPlan.id.desc(),
    ).first()
