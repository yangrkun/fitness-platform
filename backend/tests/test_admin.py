"""P7 后台：权限、统计、禁用/解禁、删动态与操作日志。"""

from app.models import AdminLog, Post, User


def _admin_headers(make_user, session_factory):
    headers = make_user("admin")
    db = session_factory()
    try:
        user = db.query(User).filter(User.username == "admin").one()
        user.is_admin = True
        db.commit()
        return headers, user.id
    finally:
        db.close()


def _user_id(session_factory, username: str) -> int:
    db = session_factory()
    try:
        return db.query(User).filter(User.username == username).one().id
    finally:
        db.close()


def test_normal_user_cannot_access_admin(client, auth_headers):
    response = client.get("/api/admin/stats", headers=auth_headers)

    assert response.status_code == 403
    assert response.json()["msg"] == "无权限访问后台"


def test_admin_stats_returns_integers(client, make_user, session_factory):
    headers, _admin_id = _admin_headers(make_user, session_factory)

    response = client.get("/api/admin/stats", headers=headers)

    assert response.status_code == 200
    assert response.json()["msg"] == "查询成功"
    data = response.json()["data"]
    for key in (
        "user_count",
        "post_count",
        "plan_count",
        "booking_count",
        "today_new_user",
        "today_new_post",
    ):
        assert isinstance(data[key], int)


def test_disable_and_enable_user_blocks_login(
    client, make_user, session_factory
):
    headers, _admin_id = _admin_headers(make_user, session_factory)
    make_user("kai")
    kai_id = _user_id(session_factory, "kai")

    disabled = client.post(
        f"/api/admin/users/{kai_id}/disable",
        json={"disabled": True},
        headers=headers,
    )
    assert disabled.status_code == 200
    assert disabled.json()["msg"] == "已禁用"

    blocked = client.post(
        "/api/user/login",
        json={"username": "kai", "password": "Test123456"},
    )
    assert blocked.status_code == 403
    assert blocked.json()["msg"] == "账号已被禁用"

    enabled = client.post(
        f"/api/admin/users/{kai_id}/disable",
        json={"disabled": False},
        headers=headers,
    )
    assert enabled.status_code == 200
    assert enabled.json()["msg"] == "已解禁"

    login = client.post(
        "/api/user/login",
        json={"username": "kai", "password": "Test123456"},
    )
    assert login.status_code == 200
    assert login.json()["msg"] == "登录成功"


def test_admin_cannot_disable_self(client, make_user, session_factory):
    headers, admin_id = _admin_headers(make_user, session_factory)

    response = client.post(
        f"/api/admin/users/{admin_id}/disable",
        json={"disabled": True},
        headers=headers,
    )

    assert response.status_code == 400
    assert response.json()["msg"] == "不能操作自己"


def test_delete_post_removes_row_and_writes_log(
    client, make_user, session_factory
):
    headers, _admin_id = _admin_headers(make_user, session_factory)
    make_user("kai")
    kai_id = _user_id(session_factory, "kai")

    db = session_factory()
    try:
        post = Post(user_id=kai_id, content="后台要删除的动态", images_json="[]")
        db.add(post)
        db.commit()
        db.refresh(post)
        post_id = post.id
    finally:
        db.close()

    response = client.delete(f"/api/admin/posts/{post_id}", headers=headers)

    assert response.status_code == 200
    assert response.json()["msg"] == "已删除"

    db = session_factory()
    try:
        assert db.get(Post, post_id) is None
        log = db.query(AdminLog).one()
        assert log.action == "delete_post"
        assert log.target_type == "post"
        assert log.target_id == post_id
    finally:
        db.close()
