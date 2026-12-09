"""P4 私信接口测试：发送、会话列表、未读、已读、分页。"""

from app.models import User


def _uid(session_factory, username: str) -> int:
    db = session_factory()
    try:
        return db.query(User).filter(User.username == username).one().id
    finally:
        db.close()


def _send(client, headers, to_user_id: int, content: str):
    return client.post(
        "/api/message/send",
        json={"to_user_id": to_user_id, "content": content},
        headers=headers,
    )


def test_send_message_and_query_with(client, auth_headers, make_user, session_factory):
    alice_id = _uid(session_factory, "alice")
    bob = make_user("bob")
    bob_id = _uid(session_factory, "bob")

    response = _send(client, auth_headers, bob_id, "今晚练什么？")
    assert response.status_code == 200
    assert response.json()["msg"] == "发送成功"
    sent = response.json()["data"]
    assert isinstance(sent["id"], int)
    assert sent["create_time"]

    as_bob = client.get(
        f"/api/message/with/{alice_id}", headers=bob
    )
    assert as_bob.status_code == 200
    assert as_bob.json()["msg"] == "查询成功"
    items = as_bob.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["id"] == sent["id"]
    assert items[0]["content"] == "今晚练什么？"
    assert items[0]["from_user_id"] == alice_id
    assert items[0]["is_mine"] is False
    assert items[0]["is_read"] is False

    as_alice = client.get(
        f"/api/message/with/{bob_id}", headers=auth_headers
    ).json()["data"]["items"]
    assert as_alice[0]["is_mine"] is True


def test_send_empty_or_too_long_content(client, auth_headers, make_user, session_factory):
    make_user("bob")
    bob_id = _uid(session_factory, "bob")

    empty = _send(client, auth_headers, bob_id, "   ")
    assert empty.status_code == 400
    assert empty.json()["msg"] == "消息内容不能为空"

    too_long = _send(client, auth_headers, bob_id, "x" * 501)
    assert too_long.status_code == 400
    assert too_long.json()["msg"] == "消息内容不能超过 500 字"


def test_cannot_message_self(client, auth_headers, session_factory):
    alice_id = _uid(session_factory, "alice")

    response = _send(client, auth_headers, alice_id, "hi")

    assert response.status_code == 400
    assert response.json()["msg"] == "不能给自己发私信"


def test_message_missing_user_returns_404(client, auth_headers):
    response = _send(client, auth_headers, 999999, "hi")

    assert response.status_code == 404
    assert response.json()["msg"] == "用户不存在"


def test_conversations_return_partner_and_unread(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    bob = make_user("bob")
    bob_id = _uid(session_factory, "bob")

    assert _send(client, auth_headers, bob_id, "第一条").status_code == 200
    assert _send(client, auth_headers, bob_id, "第二条").status_code == 200

    response = client.get("/api/message/conversations", headers=bob)
    assert response.status_code == 200
    assert response.json()["msg"] == "查询成功"
    items = response.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["user_id"] == alice_id
    assert items[0]["username"] == "alice"
    assert items[0]["nickname"] == "alice"  # 没有 profile 时回落 username
    assert items[0]["last_message"] == "第二条"
    assert items[0]["unread_count"] == 2


def test_read_messages_clears_unread(client, auth_headers, make_user, session_factory):
    alice_id = _uid(session_factory, "alice")
    bob = make_user("bob")
    bob_id = _uid(session_factory, "bob")

    _send(client, auth_headers, bob_id, "一")
    _send(client, auth_headers, bob_id, "二")

    before = client.get("/api/message/unread-count", headers=bob)
    assert before.status_code == 200
    assert before.json()["msg"] == "查询成功"
    assert before.json()["data"]["unread_count"] == 2

    read = client.post(f"/api/message/read/{alice_id}", headers=bob)
    assert read.status_code == 200
    assert read.json()["msg"] == "已标记已读"
    assert read.json()["data"]["updated"] == 2

    after = client.get("/api/message/unread-count", headers=bob)
    assert after.status_code == 200
    assert after.json()["data"]["unread_count"] == 0


def test_message_increment_with_after_id(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    bob = make_user("bob")
    bob_id = _uid(session_factory, "bob")

    first = _send(client, auth_headers, bob_id, "m1").json()["data"]["id"]
    assert _send(client, auth_headers, bob_id, "m2").status_code == 200
    assert _send(client, auth_headers, bob_id, "m3").status_code == 200

    response = client.get(
        f"/api/message/with/{alice_id}?after_id={first}", headers=bob
    )
    assert response.status_code == 200
    assert response.json()["msg"] == "查询成功"
    contents = [item["content"] for item in response.json()["data"]["items"]]
    assert contents == ["m3", "m2"]


def test_message_pagination_with_before_id(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    bob = make_user("bob")
    bob_id = _uid(session_factory, "bob")

    for content in ("m1", "m2", "m3"):
        assert _send(client, auth_headers, bob_id, content).status_code == 200

    first = client.get(
        f"/api/message/with/{alice_id}?limit=2", headers=bob
    )
    assert first.status_code == 200
    assert first.json()["msg"] == "查询成功"
    first_data = first.json()["data"]
    assert [item["content"] for item in first_data["items"]] == ["m3", "m2"]
    assert first_data["has_more"] is True

    before_id = first_data["items"][-1]["id"]
    second = client.get(
        f"/api/message/with/{alice_id}?limit=2&before_id={before_id}",
        headers=bob,
    )
    assert second.status_code == 200
    second_data = second.json()["data"]
    assert [item["content"] for item in second_data["items"]] == ["m1"]
    assert second_data["has_more"] is False
