"""用户搜索：昵称/用户名、排除自己、字段白名单、空关键词。"""

from app.models import User, UserProfile

SEARCH_URL = "/api/user/search"


def _set_profile(session_factory, username: str, nickname: str, bio: str = ""):
    db = session_factory()
    try:
        user = db.query(User).filter(User.username == username).one()
        db.add(UserProfile(user_id=user.id, nickname=nickname, bio=bio))
        db.commit()
        return user.id
    finally:
        db.close()


def test_search_by_nickname(client, make_user, session_factory):
    headers = make_user("alice")
    make_user("kai")
    kai_id = _set_profile(session_factory, "kai", "阿凯", "减脂中")

    response = client.get(
        SEARCH_URL, params={"keyword": "阿凯"}, headers=headers
    )

    assert response.status_code == 200
    items = response.json()["data"]["items"]
    assert items[0]["id"] == kai_id
    assert items[0]["nickname"] == "阿凯"
    assert items[0]["username"] == "kai"


def test_search_by_username(client, make_user, session_factory):
    headers = make_user("alice")
    make_user("kai")
    kai_id = _set_profile(session_factory, "kai", "阿凯")

    response = client.get(SEARCH_URL, params={"keyword": "kai"}, headers=headers)

    assert response.status_code == 200
    items = response.json()["data"]["items"]
    assert [item["id"] for item in items] == [kai_id]


def test_search_excludes_self(client, make_user, session_factory):
    headers = make_user("alice")
    alice_id = _set_profile(session_factory, "alice", "小杨")
    make_user("kai")
    _set_profile(session_factory, "kai", "小杨光")

    response = client.get(
        SEARCH_URL, params={"keyword": "小杨"}, headers=headers
    )

    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["data"]["items"]]
    assert alice_id not in ids
    assert len(ids) == 1


def test_search_does_not_leak_private_fields(client, make_user, session_factory):
    headers = make_user("alice")
    make_user("kai")
    _set_profile(session_factory, "kai", "阿凯")

    response = client.get(SEARCH_URL, params={"keyword": "kai"}, headers=headers)

    item = response.json()["data"]["items"][0]
    assert set(item.keys()) == {"id", "username", "nickname", "avatar", "bio"}
    for forbidden in ("phone", "password", "disabled", "create_time"):
        assert forbidden not in item


def test_search_empty_keyword(client, auth_headers):
    for keyword in ("", "   "):
        response = client.get(
            SEARCH_URL, params={"keyword": keyword}, headers=auth_headers
        )
        assert response.status_code == 400
        assert response.json()["msg"] == "请输入要搜索的用户"
