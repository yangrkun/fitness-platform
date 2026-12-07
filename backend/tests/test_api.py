"""接口层测试：用 TestClient 打真实的 FastAPI 路由。

覆盖的都是"改代码最容易悄悄坏掉"的地方：
1. 鉴权（无 token / 假 token / 跨用户越权）
2. 注册与登录的验证码风控（400 / 428 的状态码约定）
3. 项目 CRUD 与级联删除
4. 训练计划的 409 覆盖保护、进度计算

不覆盖：真实大模型调用与流式输出（依赖外网，属于手工/E2E 范畴）。
"""

from datetime import date, timedelta

from app.models import (
    ChatHistory,
    FitnessProject,
    PlanCheckin,
    TrainingPlan,
    TrainingPlanDay,
    TrainingPlanItem,
    User,
)
from app.security import verify_password
from app.services import captcha as captcha_service

PROJECT_PAYLOAD = {
    "project_name": "增肌 12 周",
    "goal": "增肌",
    "height": 178,
    "weight": 70,
    "age": 28,
    "gender": "男",
    "fit_level": "新手",
    "injury": "",
    "equipment": "哑铃、卧推凳",
    "week_train_days": 4,
    "diet_taboo": "不吃香菜",
}


def current_week_start() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday())


def _new_captcha() -> dict[str, str]:
    item = captcha_service.create_captcha()
    return {"captcha_id": item.captcha_id, "captcha_code": item.code}


def _register(client, username: str = "bob", password: str = "Test123456"):
    payload = {"username": username, "password": password, **_new_captcha()}
    return client.post("/api/user/register", json=payload)


def _create_project(client, headers, **overrides) -> int:
    payload = {**PROJECT_PAYLOAD, **overrides}
    response = client.post("/api/fitness-project/create", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]["project_id"]


def _seed_checked_plan(session_factory, project_id: int, week_start: date) -> int:
    """造一份"本周已打卡"的计划，用于验证 409 冲突。"""
    db = session_factory()
    try:
        plan = TrainingPlan(
            project_id=project_id,
            week_start=week_start,
            week_label="测试周",
            goal_snapshot="增肌",
            raw_json="{}",
        )
        db.add(plan)
        db.flush()

        day = TrainingPlanDay(
            plan_id=plan.id,
            day_index=0,
            day_label="周一",
            focus="上肢推",
            is_rest=False,
            sort_order=0,
        )
        db.add(day)
        db.flush()

        item = TrainingPlanItem(
            day_id=day.id,
            exercise="卧推",
            sets=4,
            reps="8-10",
            rest_seconds=90,
            note="",
            sort_order=0,
        )
        db.add(item)
        db.flush()

        db.add(PlanCheckin(item_id=item.id))
        db.commit()
        return plan.id
    finally:
        db.close()


# --------------------------------------------------------------------------
# 基础与鉴权
# --------------------------------------------------------------------------


def test_health_returns_unified_envelope(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 200
    assert body["data"]["status"] == "ok"


def test_projects_require_token(client):
    response = client.get("/api/fitness-project/list")

    assert response.status_code == 401
    assert response.json()["code"] == 401


def test_forged_token_is_rejected(client):
    response = client.get(
        "/api/fitness-project/list",
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert response.status_code == 401


def test_other_users_project_is_404(client, auth_headers, make_user):
    project_id = _create_project(client, auth_headers)
    other = make_user("bob")

    response = client.get(f"/api/fitness-project/{project_id}", headers=other)

    assert response.status_code == 404
    assert "不属于当前用户" in response.json()["msg"]


# --------------------------------------------------------------------------
# 注册（恒要求验证码）
# --------------------------------------------------------------------------


def test_register_without_captcha_is_rejected(client):
    response = client.post(
        "/api/user/register",
        json={"username": "bob", "password": "Test123456"},
    )

    assert response.status_code == 400
    assert "验证码" in response.json()["msg"]


def test_register_with_wrong_captcha_is_rejected(client):
    response = client.post(
        "/api/user/register",
        json={
            "username": "bob",
            "password": "Test123456",
            "captcha_id": "unknown-id",
            "captcha_code": "ABCD",
        },
    )

    assert response.status_code == 400
    assert "验证码" in response.json()["msg"]


def test_register_success_creates_hashed_user(client, session_factory):
    response = _register(client)

    assert response.status_code == 200
    assert response.json()["msg"] == "注册成功"

    db = session_factory()
    try:
        user = db.query(User).filter(User.username == "bob").one()
        assert user.password != "Test123456"
        assert verify_password("Test123456", user.password)
    finally:
        db.close()


def test_register_duplicate_username_is_rejected(client):
    assert _register(client).status_code == 200

    response = _register(client)

    assert response.status_code == 400
    assert "已存在" in response.json()["msg"]


def test_register_short_username_hits_validation_message(client):
    response = client.post(
        "/api/user/register",
        json={"username": "a", "password": "Test123456", **_new_captcha()},
    )

    assert response.status_code == 400
    assert "2-50" in response.json()["msg"]


# --------------------------------------------------------------------------
# 登录 + 懒触发风控
# --------------------------------------------------------------------------


def test_login_success_returns_usable_token(client):
    _register(client)

    response = client.post(
        "/api/user/login",
        json={"username": "bob", "password": "Test123456"},
    )

    assert response.status_code == 200
    token = response.json()["data"]["token"]

    listing = client.get(
        "/api/fitness-project/list",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listing.status_code == 200


def test_login_wrong_password_then_428_when_threshold_reached(client):
    _register(client)
    bad = {"username": "bob", "password": "wrong-pass"}

    first = client.post("/api/user/login", json=bad)
    second = client.post("/api/user/login", json=bad)
    third = client.post("/api/user/login", json=bad)

    assert first.status_code == 400
    assert second.status_code == 400
    assert third.status_code == 428
    assert "验证码" in third.json()["msg"]


def test_login_requires_captcha_once_flagged(client):
    _register(client)
    bad = {"username": "bob", "password": "wrong-pass"}
    for _ in range(3):
        client.post("/api/user/login", json=bad)

    # 即使密码正确，未带验证码也只返回 428
    response = client.post(
        "/api/user/login",
        json={"username": "bob", "password": "Test123456"},
    )
    assert response.status_code == 428


def test_login_with_wrong_captcha_is_400_and_consumes_it(client):
    _register(client)
    bad = {"username": "bob", "password": "wrong-pass"}
    for _ in range(3):
        client.post("/api/user/login", json=bad)

    response = client.post(
        "/api/user/login",
        json={
            "username": "bob",
            "password": "Test123456",
            "captcha_id": "not-exists",
            "captcha_code": "ABCD",
        },
    )

    assert response.status_code == 400
    assert "验证码" in response.json()["msg"]


def test_login_succeeds_with_captcha_and_resets_counter(client):
    _register(client)
    bad = {"username": "bob", "password": "wrong-pass"}
    for _ in range(3):
        client.post("/api/user/login", json=bad)

    first = client.post(
        "/api/user/login",
        json={"username": "bob", "password": "Test123456", **_new_captcha()},
    )
    assert first.status_code == 200

    # 计数已清零，正常登录不该再要验证码
    second = client.post(
        "/api/user/login",
        json={"username": "bob", "password": "Test123456"},
    )
    assert second.status_code == 200


# --------------------------------------------------------------------------
# 项目 CRUD
# --------------------------------------------------------------------------


def test_create_project_writes_welcome_message(client, auth_headers, session_factory):
    project_id = _create_project(client, auth_headers)

    db = session_factory()
    try:
        project = db.get(FitnessProject, project_id)
        assert project is not None
        assert project.goal == "增肌"
        assert project.system_prompt

        welcome = (
            db.query(ChatHistory).filter(ChatHistory.project_id == project_id).all()
        )
        assert len(welcome) == 1
        assert welcome[0].role == "assistant"
    finally:
        db.close()


def test_project_list_and_detail(client, auth_headers):
    project_id = _create_project(client, auth_headers)

    listing = client.get("/api/fitness-project/list", headers=auth_headers)
    detail = client.get(f"/api/fitness-project/{project_id}", headers=auth_headers)

    assert listing.status_code == 200
    assert [row["id"] for row in listing.json()["data"]] == [project_id]
    assert detail.json()["data"]["project_name"] == "增肌 12 周"


def test_update_project_refreshes_system_prompt(client, auth_headers):
    project_id = _create_project(client, auth_headers)
    payload = {**PROJECT_PAYLOAD, "diet_taboo": "不吃辣"}

    response = client.put(
        f"/api/fitness-project/{project_id}",
        json=payload,
        headers=auth_headers,
    )
    detail = client.get(f"/api/fitness-project/{project_id}", headers=auth_headers)

    assert response.status_code == 200
    assert detail.json()["data"]["diet_taboo"] == "不吃辣"
    assert "不吃辣" in detail.json()["data"]["system_prompt"]


def test_delete_project_cascades_chat_history(client, auth_headers, session_factory):
    project_id = _create_project(client, auth_headers)

    response = client.delete(f"/api/fitness-project/{project_id}", headers=auth_headers)

    assert response.status_code == 200
    assert client.get("/api/fitness-project/list", headers=auth_headers).json()["data"] == []

    db = session_factory()
    try:
        assert db.query(ChatHistory).filter(
            ChatHistory.project_id == project_id
        ).count() == 0
    finally:
        db.close()


# --------------------------------------------------------------------------
# 训练计划
# --------------------------------------------------------------------------


def test_plan_current_is_null_when_no_plan(client, auth_headers):
    project_id = _create_project(client, auth_headers)

    response = client.get(
        f"/api/plan/current?project_id={project_id}", headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["data"] is None


def test_plan_generate_rejects_non_monday(client, auth_headers):
    project_id = _create_project(client, auth_headers)
    tuesday = current_week_start() + timedelta(days=1)

    response = client.post(
        "/api/plan/generate",
        json={"project_id": project_id, "week_start": tuesday.isoformat()},
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert "周一" in response.json()["msg"]


def test_plan_generate_returns_409_when_week_has_checkins(
    client, auth_headers, session_factory
):
    project_id = _create_project(client, auth_headers)
    _seed_checked_plan(session_factory, project_id, current_week_start())

    response = client.post(
        "/api/plan/generate",
        json={"project_id": project_id, "force": False},
        headers=auth_headers,
    )

    assert response.status_code == 409
    assert "打卡" in response.json()["msg"]


def test_plan_current_reports_progress(client, auth_headers, session_factory):
    project_id = _create_project(client, auth_headers)
    plan_id = _seed_checked_plan(session_factory, project_id, current_week_start())

    response = client.get(
        f"/api/plan/current?project_id={project_id}", headers=auth_headers
    )

    body = response.json()["data"]
    assert response.status_code == 200
    assert body["plan_id"] == plan_id
    assert body["progress"] == {"completed": 1, "total": 1, "rate": 1.0}
    assert body["days"][0]["items"][0]["completed"] is True


def test_checkin_rejects_foreign_item(client, auth_headers, make_user, session_factory):
    project_id = _create_project(client, auth_headers)
    _seed_checked_plan(session_factory, project_id, current_week_start())
    other = make_user("bob")

    response = client.post("/api/plan/checkin", json={"item_id": 1}, headers=other)

    assert response.status_code == 404


# --------------------------------------------------------------------------
# 对话历史
# --------------------------------------------------------------------------


def test_chat_history_returns_messages_in_order(client, auth_headers, session_factory):
    project_id = _create_project(client, auth_headers)
    db = session_factory()
    try:
        db.add(ChatHistory(project_id=project_id, role="user", content="第一句"))
        db.add(ChatHistory(project_id=project_id, role="assistant", content="第二句"))
        db.commit()
    finally:
        db.close()

    response = client.get(f"/api/chat/history?project_id={project_id}", headers=auth_headers)

    body = response.json()["data"]
    contents = [row["content"] for row in body["items"]]
    assert response.status_code == 200
    # 第一条是建项目时自动写入的欢迎语（会补上免责声明），后面才是造的两条
    assert contents[0].startswith("你好，我是你的 AI 教练。")
    assert "仅作参考" in contents[0]
    assert contents[1:] == ["第一句", "第二句"]
    assert body["has_more"] is False


def test_chat_history_pages_backwards(client, auth_headers, session_factory):
    project_id = _create_project(client, auth_headers)
    db = session_factory()
    try:
        for index in range(5):
            db.add(ChatHistory(project_id=project_id, role="user", content=f"第{index}条"))
        db.commit()
    finally:
        db.close()

    first = client.get(
        f"/api/chat/history?project_id={project_id}&limit=2", headers=auth_headers
    ).json()["data"]
    assert [row["content"] for row in first["items"]] == ["第3条", "第4条"]
    assert first["has_more"] is True

    oldest_id = first["items"][0]["id"]
    second = client.get(
        f"/api/chat/history?project_id={project_id}&limit=2&before_id={oldest_id}",
        headers=auth_headers,
    ).json()["data"]
    assert [row["content"] for row in second["items"]] == ["第1条", "第2条"]
    assert second["has_more"] is True

    oldest_id = second["items"][0]["id"]
    third = client.get(
        f"/api/chat/history?project_id={project_id}&limit=2&before_id={oldest_id}",
        headers=auth_headers,
    ).json()["data"]
    assert len(third["items"]) == 2  # 欢迎语 + 第0条
    assert third["has_more"] is False


def test_chat_history_rejects_bad_limit(client, auth_headers):
    project_id = _create_project(client, auth_headers)

    response = client.get(
        f"/api/chat/history?project_id={project_id}&limit=500", headers=auth_headers
    )

    assert response.status_code == 400