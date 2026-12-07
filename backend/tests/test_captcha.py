"""图形验证码与登录失败计数（懒触发风控）的单测。"""

import time

import pytest

from app.services import captcha as cap


@pytest.fixture(autouse=True)
def _clean_state():
    cap.reset_all()
    yield
    cap.reset_all()


def test_create_captcha_returns_png_data_uri():
    item = cap.create_captcha()

    assert item.captcha_id
    assert len(item.code) == 4
    assert item.image.startswith("data:image/png;base64,")


def test_code_charset_excludes_confusable_characters():
    for _ in range(50):
        code = cap.create_captcha().code
        assert not set(code) & set("OI01")
        assert code.isupper() or code.isdigit() or code.isalnum()


def test_verify_accepts_correct_code_case_insensitive():
    item = cap.create_captcha()

    assert cap.verify_captcha(item.captcha_id, item.code.lower()) is True


def test_verify_is_one_time_use():
    item = cap.create_captcha()

    assert cap.verify_captcha(item.captcha_id, item.code) is True
    # 同一个 id 不能重放
    assert cap.verify_captcha(item.captcha_id, item.code) is False


def test_verify_rejects_wrong_code_and_consumes_it():
    item = cap.create_captcha()

    assert cap.verify_captcha(item.captcha_id, "ZZZZ") is False
    assert cap.verify_captcha(item.captcha_id, item.code) is False


def test_verify_rejects_missing_input():
    assert cap.verify_captcha(None, "ABCD") is False
    assert cap.verify_captcha("some-id", None) is False


def test_verify_rejects_expired_captcha(monkeypatch):
    item = cap.create_captcha()
    later = time.time() + cap.captcha_ttl() + 1
    monkeypatch.setattr(cap.time, "time", lambda: later)

    assert cap.verify_captcha(item.captcha_id, item.code) is False


def test_needs_captcha_only_after_threshold():
    assert cap.needs_captcha("demo", "1.1.1.1") is False

    cap.record_login_failure("demo", "1.1.1.1")
    cap.record_login_failure("demo", "1.1.1.1")
    assert cap.needs_captcha("demo", "1.1.1.1") is False

    cap.record_login_failure("demo", "1.1.1.1")
    assert cap.needs_captcha("demo", "1.1.1.1") is True


def test_failure_count_is_per_username_and_ip():
    for _ in range(3):
        cap.record_login_failure("demo", "1.1.1.1")

    assert cap.needs_captcha("demo", "2.2.2.2") is False
    assert cap.needs_captcha("other", "1.1.1.1") is False


def test_reset_clears_failure_count():
    for _ in range(3):
        cap.record_login_failure("demo", "1.1.1.1")
    cap.reset_login_failure("demo", "1.1.1.1")

    assert cap.needs_captcha("demo", "1.1.1.1") is False


def test_failure_window_expires(monkeypatch):
    for _ in range(3):
        cap.record_login_failure("demo", "1.1.1.1")
    later = time.time() + 601
    monkeypatch.setattr(cap.time, "time", lambda: later)

    assert cap.needs_captcha("demo", "1.1.1.1") is False