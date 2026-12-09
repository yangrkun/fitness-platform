"""P4 关注接口测试：幂等、自关注、404、LEFT JOIN 回落、分页。"""

from app.models import User, UserFollow


def _uid(session_factory, username: str) -> int:
    db = session_factory()
    try:
        return db.query(User).filter(User.username == username).one().id
    finally:
        db.close()


def _follow_rows(session_factory, follower_id: int) -> int:
    db = session_factory()
    try:
        return (
            db.query(UserFollow)
            .filter(UserFollow.follower_id == follower_id)
            .count()
        )
    finally:
        db.close()


def test_follow_success_and_appears_in_following(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    make_user("bob")
    bob_id = _uid(session_factory, "bob")

    response = client.post(f"/api/follow/{bob_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["msg"] == "已关注"
    data = response.json()["data"]
    assert data["following_count"] == 1
    assert data["follower_count"] == 1

    listing = client.get(
        f"/api/follow/following?user_id={alice_id}", headers=auth_headers
    )
    assert listing.status_code == 200
    assert listing.json()["msg"] == "查询成功"
    items = listing.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["user_id"] == bob_id
    assert items[0]["nickname"] == "bob"
    assert items[0]["is_following"] is True
    assert listing.json()["data"]["has_more"] is False


def test_duplicate_follow_is_idempotent(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    make_user("bob")
    bob_id = _uid(session_factory, "bob")

    first = client.post(f"/api/follow/{bob_id}", headers=auth_headers)
    second = client.post(f"/api/follow/{bob_id}", headers=auth_headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["msg"] == "已关注"
    assert second.json()["data"]["following_count"] == 1
    assert _follow_rows(session_factory, alice_id) == 1


def test_unfollow_is_idempotent(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    make_user("bob")
    bob_id = _uid(session_factory, "bob")

    client.post(f"/api/follow/{bob_id}", headers=auth_headers)

    first = client.delete(f"/api/follow/{bob_id}", headers=auth_headers)
    second = client.delete(f"/api/follow/{bob_id}", headers=auth_headers)

    assert first.status_code == 200
    assert first.json()["msg"] == "已取关"
    assert first.json()["data"]["following_count"] == 0
    assert second.status_code == 200
    assert second.json()["msg"] == "已取关"
    assert _follow_rows(session_factory, alice_id) == 0


def test_cannot_follow_self(client, auth_headers, session_factory):
    alice_id = _uid(session_factory, "alice")

    response = client.post(f"/api/follow/{alice_id}", headers=auth_headers)

    assert response.status_code == 400
    assert response.json()["msg"] == "不能关注自己"


def test_follow_missing_user_returns_404(client, auth_headers):
    response = client.post("/api/follow/999999", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["msg"] == "用户不存在"


def test_following_falls_back_to_username_without_profile(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    make_user("bob")
    bob_id = _uid(session_factory, "bob")

    client.post(f"/api/follow/{bob_id}", headers=auth_headers)

    items = client.get(
        f"/api/follow/following?user_id={alice_id}", headers=auth_headers
    ).json()["data"]["items"]

    assert items[0]["username"] == "bob"
    assert items[0]["nickname"] == "bob"  # 没有 user_profile 时回落 username
    assert items[0]["avatar"] == ""
    assert items[0]["bio"] == ""


def test_followers_list(client, auth_headers, make_user, session_factory):
    alice_id = _uid(session_factory, "alice")
    bob = make_user("bob")
    bob_id = _uid(session_factory, "bob")

    follow = client.post(f"/api/follow/{alice_id}", headers=bob)
    assert follow.status_code == 200
    assert follow.json()["msg"] == "已关注"

    response = client.get(
        f"/api/follow/followers?user_id={alice_id}", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["msg"] == "查询成功"
    items = response.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["user_id"] == bob_id
    assert items[0]["nickname"] == "bob"
    assert items[0]["is_following"] is False  # alice 还没回关 bob


def test_following_pagination_with_before_id(
    client, auth_headers, make_user, session_factory
):
    alice_id = _uid(session_factory, "alice")
    make_user("bob")
    make_user("carol")
    make_user("dave")
    bob_id = _uid(session_factory, "bob")
    carol_id = _uid(session_factory, "carol")
    dave_id = _uid(session_factory, "dave")

    for user_id in (bob_id, carol_id, dave_id):
        assert (
            client.post(f"/api/follow/{user_id}", headers=auth_headers).status_code
            == 200
        )

    first = client.get(
        f"/api/follow/following?user_id={alice_id}&limit=2", headers=auth_headers
    )
    first_data = first.json()["data"]
    assert first.status_code == 200
    assert first.json()["msg"] == "查询成功"
    assert len(first_data["items"]) == 2
    assert first_data["has_more"] is True
    assert [item["user_id"] for item in first_data["items"]] == [dave_id, carol_id]

    before_id = first_data["items"][-1]["follow_id"]
    second = client.get(
        f"/api/follow/following?user_id={alice_id}&limit=2&before_id={before_id}",
        headers=auth_headers,
    )
    second_data = second.json()["data"]
    assert second.status_code == 200
    assert second.json()["msg"] == "查询成功"
    assert len(second_data["items"]) == 1
    assert second_data["has_more"] is False
    assert second_data["items"][0]["user_id"] == bob_id
