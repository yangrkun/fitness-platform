"""P3 方案市场：复制方案的接口测试。"""

from datetime import date, timedelta
from decimal import Decimal

from app.models import TrainingPlan, TrainingPlanDay, TrainingPlanItem

PROJECT_PAYLOAD = {
    "project_name": "复制目标项目",
    "goal": "增肌",
    "height": 178,
    "weight": 70,
    "age": 28,
    "gender": "男",
    "fit_level": "新手",
    "injury": "",
    "equipment": "哑铃",
    "week_train_days": 4,
    "diet_taboo": "",
}


def current_week_start() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday())


def _create_project(client, headers) -> int:
    response = client.post(
        "/api/fitness-project/create", json=PROJECT_PAYLOAD, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]["project_id"]


def _seed_plan(
    session_factory,
    project_id: int,
    *,
    is_public: bool = True,
    week_start: date | None = None,
    title: str = "测试方案",
    summary: str = "徒手 + 弹力带",
    price: Decimal = Decimal("19.90"),
) -> int:
    """1 个训练日（2 个动作）+ 1 个休息日。"""
    db = session_factory()
    try:
        plan = TrainingPlan(
            project_id=project_id,
            week_start=week_start or current_week_start(),
            week_label="测试周",
            goal_snapshot="增肌",
            raw_json="{}",
            is_public=is_public,
            price=price,
            title=title,
            summary=summary,
        )
        db.add(plan)
        db.flush()

        day = TrainingPlanDay(
            plan_id=plan.id,
            day_index=0,
            day_label="第1天",
            focus="全身",
            is_rest=False,
            sort_order=0,
        )
        db.add(day)
        db.flush()
        for index, exercise in enumerate(("深蹲", "俯卧撑")):
            db.add(
                TrainingPlanItem(
                    day_id=day.id,
                    exercise=exercise,
                    sets=3,
                    reps="10",
                    rest_seconds=60,
                    note="",
                    sort_order=index,
                )
            )
        db.add(
            TrainingPlanDay(
                plan_id=plan.id,
                day_index=1,
                day_label="第2天",
                focus="休息",
                is_rest=True,
                sort_order=1,
            )
        )
        db.commit()
        return plan.id
    finally:
        db.close()


def _day_count(session_factory, plan_id: int) -> int:
    db = session_factory()
    try:
        return db.query(TrainingPlanDay).filter_by(plan_id=plan_id).count()
    finally:
        db.close()


def _item_count(session_factory, plan_id: int) -> int:
    db = session_factory()
    try:
        return (
            db.query(TrainingPlanItem)
            .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
            .filter(TrainingPlanDay.plan_id == plan_id)
            .count()
        )
    finally:
        db.close()


def test_copy_market_plan_success(
    client, auth_headers, make_user, session_factory
):
    source_project = _create_project(client, auth_headers)
    source_id = _seed_plan(session_factory, source_project, title="阿凯的方案")

    bob = make_user("bob")
    target_project = _create_project(client, bob)
    source_days_before = _day_count(session_factory, source_id)

    response = client.post(
        f"/api/plan/{source_id}/copy",
        json={"project_id": target_project},
        headers=bob,
    )
    assert response.status_code == 200, response.text
    assert response.json()["msg"] == "复制成功"
    data = response.json()["data"]
    assert data["project_id"] == target_project

    new_id = data["plan_id"]
    db = session_factory()
    try:
        new_plan = db.get(TrainingPlan, new_id)
        assert new_plan.copied_from == source_id
        assert new_plan.is_public is False
        assert float(new_plan.price) == 0
        assert new_plan.title == "阿凯的方案"
        assert new_plan.summary == "徒手 + 弹力带"
    finally:
        db.close()

    assert _item_count(session_factory, new_id) == _item_count(
        session_factory, source_id
    )
    assert _day_count(session_factory, source_id) == source_days_before


def test_copy_same_week_conflict_returns_409(
    client, auth_headers, make_user, session_factory
):
    source_project = _create_project(client, auth_headers)
    source_id = _seed_plan(session_factory, source_project)

    bob = make_user("bob")
    target_project = _create_project(client, bob)
    _seed_plan(session_factory, target_project, is_public=False)

    response = client.post(
        f"/api/plan/{source_id}/copy",
        json={"project_id": target_project},
        headers=bob,
    )

    assert response.status_code == 409
    assert response.json()["msg"] == "该项目这一周已经有计划了"

    db = session_factory()
    try:
        assert db.query(TrainingPlan).filter_by(project_id=target_project).count() == 1
    finally:
        db.close()


def test_copy_to_others_project_returns_403(
    client, auth_headers, make_user, session_factory
):
    source_project = _create_project(client, auth_headers)
    source_id = _seed_plan(session_factory, source_project)

    alice_target = _create_project(client, auth_headers)
    bob = make_user("bob")

    response = client.post(
        f"/api/plan/{source_id}/copy",
        json={"project_id": alice_target},
        headers=bob,
    )

    assert response.status_code == 403
    assert response.json()["msg"] == "无权操作"
