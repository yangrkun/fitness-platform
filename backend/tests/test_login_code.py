"""P5 Mock 验证码登录：发码、限频、登录、自动注册、一次性。"""

from datetime import datetime, timedelta

from app.models import SmsCode, User, UserProfile

PHONE = "13800138000"


def _send(client, phone: str = PHONE):
    return client.post("/api/user/send-code", json={"phone": phone})


def _login(client, code: str, phone: str = PHONE):
    return client.post(
        "/api/user/login-by-code", json={"phone": phone, "code": code}
    )


def test_send_code_success(client):
    response = _send(client)

    assert response.status_code == 200
    assert response.json()["msg"] == "发送成功"
    data = response.json()["data"]
    assert len(data["code"]) == 6 and data["code"].isdigit()
    assert data["tip"] == "演示环境，验证码直接显示"


def test_send_code_bad_phone(client):
    response = _send(client, "12345")

    assert response.status_code == 400
    assert response.json()["msg"] == "手机号格式不正确"


def test_send_code_too_frequent(client):
    assert _send(client).status_code == 200

    second = _send(client)

    assert second.status_code == 429
    assert second.json()["msg"] == "发送太频繁，请稍后再试"


def test_login_with_wrong_code(client):
    code = _send(client).json()["data"]["code"]
    wrong = "000000" if code != "000000" else "111111"

    response = _login(client, wrong)

    assert response.status_code == 400
    assert response.json()["msg"] == "验证码不正确"


def test_login_with_expired_code(client, session_factory):
    code = _send(client).json()["data"]["code"]
    db = session_factory()
    try:
        db.query(SmsCode).filter(SmsCode.phone == PHONE).update(
            {"expire_at": datetime.now() - timedelta(minutes=1)}
        )
        db.commit()
    finally:
        db.close()

    response = _login(client, code)

    assert response.status_code == 400
    assert response.json()["msg"] == "验证码已过期"


def test_new_phone_auto_registers(client, session_factory):
    code = _send(client).json()["data"]["code"]

    response = _login(client, code)

    assert response.status_code == 200
    assert response.json()["msg"] == "登录成功"
    data = response.json()["data"]
    expected_username = f"u{PHONE[-6:]}"
    assert data["username"] == expected_username
    assert data["token"]
    assert isinstance(data["user_id"], int)

    db = session_factory()
    try:
        user = db.query(User).filter(User.username == expected_username).one()
        profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).one()
        assert profile.nickname == expected_username
    finally:
        db.close()


def test_existing_phone_logs_into_same_user(client, session_factory):
    first_code = _send(client).json()["data"]["code"]
    first = _login(client, first_code)
    assert first.status_code == 200
    first_user_id = first.json()["data"]["user_id"]

    db = session_factory()
    try:
        db.query(SmsCode).filter(SmsCode.phone == PHONE).update(
            {"create_time": datetime.now() - timedelta(seconds=120)}
        )
        db.commit()
    finally:
        db.close()

    second_code = _send(client).json()["data"]["code"]
    second = _login(client, second_code)

    assert second.status_code == 200
    assert second.json()["data"]["user_id"] == first_user_id

    db = session_factory()
    try:
        assert (
            db.query(User)
            .filter(User.username == f"u{PHONE[-6:]}")
            .count()
            == 1
        )
    finally:
        db.close()


def test_code_can_only_be_used_once(client):
    code = _send(client).json()["data"]["code"]
    assert _login(client, code).status_code == 200

    second = _login(client, code)

    assert second.status_code == 400
    assert second.json()["msg"] == "验证码已失效"
