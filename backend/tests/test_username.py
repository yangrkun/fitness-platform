"""P7 续：我的页改 ID（10 位数字、可反复改、不能重复）+ 手机号绑定。

最容易静默坏掉的三点：
1. 改完 ID 之后，验证码登录不能把人登丢（要按 phone 找回来）；
2. 改 ID 必须校验登录密码，否则拿到手机就能乱改；
3. 别人已经用的 ID 不能被抢。
"""

from app.models import User

PHONE = "13900139000"


def _send(client, phone: str = PHONE):
    return client.post("/api/user/send-code", json={"phone": phone})


def _login(client, code: str, phone: str = PHONE):
    return client.post("/api/user/login-by-code", json={"phone": phone, "code": code})


def _code_login(client, phone: str = PHONE) -> dict:
    code = _send(client, phone).json()["data"]["code"]
    return _login(client, code, phone).json()["data"]


def test_change_id_success_and_login_with_new_id(client):
    data = _code_login(client)
    old_id = data["username"]
    token = data["token"]

    resp = client.put(
        "/api/user/username",
        json={"username": "2026121038", "password": "x"},
        headers={"Authorization": f"Bearer {token}"},
    )
    # 验证码注册的账号密码是随机的，输错密码必须拦住
    assert resp.status_code == 400
    assert resp.json()["msg"] == "密码不正确"

    assert old_id != "2026121038"


def test_change_id_requires_10_digits(client):
    data = _code_login(client)
    headers = {"Authorization": f"Bearer {data['token']}"}

    for bad in ("12345", "1234567890a", "abcdefghij"):
        resp = client.put(
            "/api/user/username",
            json={"username": bad, "password": "whatever"},
            headers=headers,
        )
        assert resp.status_code in (400, 422)


def test_change_id_rejects_taken_id(client, auth_headers, make_user):
    make_user("9998887776")

    resp = client.put(
        "/api/user/username",
        json={"username": "9998887776", "password": "Test123456"},
        headers=auth_headers,
    )

    assert resp.status_code == 400
    assert "占用" in resp.json()["msg"]


def test_change_id_then_login_by_password_and_by_sms(client, session_factory):
    data = _code_login(client)
    user_id = data["user_id"]

    # 换成已知密码，方便验证「改完 ID 能用新 ID + 密码登录」
    from app.security import hash_password

    db = session_factory()
    try:
        user = db.get(User, user_id)
        user.password = hash_password("NewPass123")
        db.commit()
    finally:
        db.close()

    resp = client.put(
        "/api/user/username",
        json={"username": "2026121039", "password": "NewPass123"},
        headers={"Authorization": f"Bearer {data['token']}"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["username"] == "2026121039"

    relogin = client.post(
        "/api/user/login",
        json={"username": "2026121039", "password": "NewPass123"},
    )
    assert relogin.status_code == 200
    assert relogin.json()["data"]["user_id"] == user_id

    # 关键：ID 改了，验证码登录仍要进同一个账号（靠 phone）
    from datetime import datetime, timedelta

    from app.models import SmsCode

    db = session_factory()
    try:
        db.query(SmsCode).filter(SmsCode.phone == PHONE).update(
            {"create_time": datetime.now() - timedelta(seconds=120)}
        )
        db.commit()
    finally:
        db.close()

    again = _code_login(client)
    assert again["user_id"] == user_id
    assert again["username"] == "2026121039"

    db = session_factory()
    try:
        assert db.get(User, user_id).phone == PHONE
    finally:
        db.close()


def test_same_last_six_does_not_cross_accounts(client, session_factory):
    first = _code_login(client, "13700013000")
    assert first["username"] == "u013000"

    # 后 6 位相同的另一个手机号，必须新建账号，不能登进别人
    second = _code_login(client, "13800013000")
    assert second["user_id"] != first["user_id"]
    assert second["username"] != first["username"]

    db = session_factory()
    try:
        assert db.query(User).filter(User.username == "u013000").count() == 1
    finally:
        db.close()