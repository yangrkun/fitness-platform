"""P7 后台：权限、统计、禁用/解禁、删动态、评论、预约与模型调用。"""

from datetime import datetime, timedelta

from app.models import (
    AdminLog,
    Booking,
    DirectMessage,
    LlmCallLog,
    Post,
    PostComment,
    User,
)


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


def test_normal_user_cannot_access_new_admin_endpoints(client, auth_headers):
    for path in ("/api/admin/bookings", "/api/admin/comments", "/api/admin/llm"):
        response = client.get(path, headers=auth_headers)
        assert response.status_code == 403
        assert response.json()["msg"] == "无权限访问后台"


def test_admin_stats_extended_counts(client, make_user, session_factory):
    headers, admin_id = _admin_headers(make_user, session_factory)
    make_user("kai")
    kai_id = _user_id(session_factory, "kai")

    db = session_factory()
    try:
        post = Post(user_id=kai_id, content="统计用动态", images_json="[]")
        db.add(post)
        db.commit()
        db.refresh(post)
        db.add(PostComment(post_id=post.id, user_id=kai_id, content="统计用评论"))
        db.add(
            Booking(
                user_id=kai_id,
                place_id="P-STATS",
                place_name="统计场馆",
                place_address="测试地址",
                booking_time=datetime.now() + timedelta(days=1),
                status="pending",
            )
        )
        db.add(
            DirectMessage(
                from_user_id=kai_id,
                to_user_id=admin_id,
                content="统计用私信",
            )
        )
        db.commit()
    finally:
        db.close()

    data = client.get("/api/admin/stats", headers=headers).json()["data"]

    assert data["direct_message_count"] == 1
    assert data["comment_count"] == 1
    assert data["today_new_booking"] == 1


def test_admin_bookings_pagination(client, make_user, session_factory):
    headers, _admin_id = _admin_headers(make_user, session_factory)
    make_user("kai")
    kai_id = _user_id(session_factory, "kai")

    db = session_factory()
    try:
        for index in range(3):
            db.add(
                Booking(
                    user_id=kai_id,
                    place_id=f"P-PAGE-{index}",
                    place_name=f"分页场馆{index}",
                    place_address="测试地址",
                    booking_time=datetime.now() + timedelta(days=index + 1),
                    status="pending",
                )
            )
        db.commit()
    finally:
        db.close()

    first = client.get(
        "/api/admin/bookings?page=1&page_size=2", headers=headers
    ).json()["data"]
    second = client.get(
        "/api/admin/bookings?page=2&page_size=2", headers=headers
    ).json()["data"]

    assert first["total"] == 3
    assert len(first["items"]) == 2
    assert len(second["items"]) == 1


def test_admin_bookings_status_filter(client, make_user, session_factory):
    headers, _admin_id = _admin_headers(make_user, session_factory)
    make_user("kai")
    kai_id = _user_id(session_factory, "kai")

    db = session_factory()
    try:
        db.add(
            Booking(
                user_id=kai_id,
                place_id="P-FUTURE",
                place_name="未来预约",
                place_address="测试地址",
                booking_time=datetime.now() + timedelta(days=1),
                status="pending",
            )
        )
        db.add(
            Booking(
                user_id=kai_id,
                place_id="P-PAST",
                place_name="过期预约",
                place_address="测试地址",
                booking_time=datetime.now() - timedelta(days=1),
                status="pending",
            )
        )
        db.add(
            Booking(
                user_id=kai_id,
                place_id="P-CANCELLED",
                place_name="已取消预约",
                place_address="测试地址",
                booking_time=datetime.now() + timedelta(days=2),
                status="cancelled",
            )
        )
        db.commit()
    finally:
        db.close()

    pending = client.get(
        "/api/admin/bookings?status=pending", headers=headers
    ).json()["data"]
    finished = client.get(
        "/api/admin/bookings?status=finished", headers=headers
    ).json()["data"]
    cancelled = client.get(
        "/api/admin/bookings?status=cancelled", headers=headers
    ).json()["data"]

    assert pending["total"] == 1
    assert pending["items"][0]["status"] == "pending"
    assert finished["total"] == 1
    assert finished["items"][0]["status"] == "finished"
    assert cancelled["total"] == 1
    assert cancelled["items"][0]["status"] == "cancelled"


def test_admin_comments_include_parent_info(client, make_user, session_factory):
    headers, _admin_id = _admin_headers(make_user, session_factory)
    make_user("kai")
    kai_id = _user_id(session_factory, "kai")

    db = session_factory()
    try:
        post = Post(user_id=kai_id, content="评论用动态", images_json="[]", comment_count=2)
        db.add(post)
        db.commit()
        db.refresh(post)
        parent = PostComment(post_id=post.id, user_id=kai_id, content="根评论")
        db.add(parent)
        db.commit()
        db.refresh(parent)
        reply = PostComment(
            post_id=post.id,
            user_id=kai_id,
            content="回复内容",
            parent_id=parent.id,
            reply_to_user_id=kai_id,
            reply_to_nickname="阿凯",
        )
        db.add(reply)
        db.commit()
        db.refresh(reply)
        reply_id = reply.id
        parent_id = parent.id
        post_id = post.id
    finally:
        db.close()

    data = client.get("/api/admin/comments?page_size=10", headers=headers).json()[
        "data"
    ]

    assert data["total"] == 2
    item = next(row for row in data["items"] if row["id"] == reply_id)
    assert item["parent_id"] == parent_id
    assert item["reply_to_nickname"] == "阿凯"
    assert item["post_id"] == post_id


def test_admin_delete_comment_updates_count_and_log(
    client, make_user, session_factory
):
    headers, _admin_id = _admin_headers(make_user, session_factory)
    make_user("kai")
    kai_id = _user_id(session_factory, "kai")

    db = session_factory()
    try:
        post = Post(user_id=kai_id, content="删评论用动态", images_json="[]", comment_count=2)
        db.add(post)
        db.commit()
        db.refresh(post)
        parent = PostComment(post_id=post.id, user_id=kai_id, content="保留的根评论")
        db.add(parent)
        db.commit()
        db.refresh(parent)
        reply = PostComment(
            post_id=post.id,
            user_id=kai_id,
            content="要删的回复",
            parent_id=parent.id,
            reply_to_user_id=kai_id,
            reply_to_nickname="阿凯",
        )
        db.add(reply)
        db.commit()
        db.refresh(reply)
        reply_id = reply.id
        parent_id = parent.id
        post_id = post.id
    finally:
        db.close()

    response = client.delete(f"/api/admin/comments/{reply_id}", headers=headers)

    assert response.status_code == 200
    assert response.json()["msg"] == "已删除"

    db = session_factory()
    try:
        assert db.get(PostComment, reply_id) is None
        assert db.get(PostComment, parent_id) is not None
        assert db.get(Post, post_id).comment_count == 1
        log = db.query(AdminLog).one()
        assert log.action == "delete_comment"
        assert log.target_type == "comment"
        assert log.target_id == reply_id
    finally:
        db.close()


def test_admin_delete_missing_comment(client, make_user, session_factory):
    headers, _admin_id = _admin_headers(make_user, session_factory)

    response = client.delete("/api/admin/comments/999999", headers=headers)

    assert response.status_code == 404
    assert response.json()["msg"] == "评论不存在"


def test_admin_llm_summary_by_scene(client, make_user, session_factory):
    headers, _admin_id = _admin_headers(make_user, session_factory)

    db = session_factory()
    try:
        db.add_all(
            [
                LlmCallLog(
                    scene="chat",
                    model="test-model",
                    prompt_tokens=4,
                    completion_tokens=6,
                    total_tokens=10,
                    duration_ms=100,
                    success=True,
                ),
                LlmCallLog(
                    scene="chat",
                    model="test-model",
                    prompt_tokens=8,
                    completion_tokens=12,
                    total_tokens=20,
                    duration_ms=300,
                    success=False,
                ),
                LlmCallLog(
                    scene="plan",
                    model="test-model",
                    prompt_tokens=10,
                    completion_tokens=20,
                    total_tokens=30,
                    duration_ms=200,
                    success=True,
                ),
            ]
        )
        db.commit()
    finally:
        db.close()

    data = client.get("/api/admin/llm", headers=headers).json()["data"]
    summary = {row["scene"]: row for row in data["summary"]}

    assert summary["chat"]["call_count"] == 2
    assert summary["chat"]["total_tokens"] == 30
    assert summary["chat"]["avg_duration_ms"] == 200
    assert summary["chat"]["failed_count"] == 1
    assert summary["plan"]["call_count"] == 1
    assert len(data["logs"]) == 3
