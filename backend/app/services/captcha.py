"""图形验证码与登录失败计数。

设计要点：
1. 验证码一次性使用，校验无论成功失败都立刻作废，避免重放。
2. 登录失败计数用于「懒触发」：连续失败达到阈值才要求验证码，
   正常用户几乎不会看到验证码，爆破方会被卡住。
3. 全部状态放在进程内，单 worker 部署够用；多 worker / 多实例时要换成 Redis。
"""

from __future__ import annotations

import base64
import io
import secrets
import string
import time
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

# 去掉容易看错的 0/O、1/I/L
_CODE_CHARS = "".join(ch for ch in string.ascii_uppercase + string.digits if ch not in "OI01")
_CODE_LENGTH = 4
_TTL_SECONDS = 120
_MAX_ENTRIES = 5000

_FAIL_WINDOW_SECONDS = 600
_FAIL_THRESHOLD = 3
_FAIL_MAX_KEYS = 5000

_captcha_store: dict[str, tuple[str, float]] = {}
_fail_store: dict[str, tuple[int, float]] = {}


@dataclass(frozen=True)
class Captcha:
    captcha_id: str
    code: str
    image: str


# --------------------------------------------------------------------------
# 验证码
# --------------------------------------------------------------------------


def _prune_captchas(now: float) -> None:
    if len(_captcha_store) <= _MAX_ENTRIES:
        return
    expired = [key for key, (_, deadline) in _captcha_store.items() if deadline <= now]
    for key in expired:
        _captcha_store.pop(key, None)


def _render(code: str) -> str:
    """把验证码画成 PNG，返回 data URI。"""

    width, height = 120, 40
    image = Image.new("RGB", (width, height), (247, 248, 246))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=26)

    # 背景干扰线
    for _ in range(4):
        start = (secrets.randbelow(width), secrets.randbelow(height))
        end = (secrets.randbelow(width), secrets.randbelow(height))
        draw.line([start, end], fill=(210, 216, 210), width=1)

    # 每个字符轻微错位，增加机器识别难度
    step = width // (_CODE_LENGTH + 1)
    for index, char in enumerate(code):
        x = step * (index + 1) - 10 + secrets.randbelow(6) - 3
        y = 4 + secrets.randbelow(7)
        draw.text((x, y), char, font=font, fill=(31, 61, 45))

    # 噪点
    for _ in range(60):
        draw.point((secrets.randbelow(width), secrets.randbelow(height)), fill=(205, 212, 205))

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def create_captcha() -> Captcha:
    now = time.time()
    _prune_captchas(now)

    code = "".join(secrets.choice(_CODE_CHARS) for _ in range(_CODE_LENGTH))
    captcha_id = secrets.token_urlsafe(16)
    _captcha_store[captcha_id] = (code, now + _TTL_SECONDS)
    return Captcha(captcha_id=captcha_id, code=code, image=_render(code))


def verify_captcha(captcha_id: str | None, code: str | None) -> bool:
    """校验并作废验证码。无论对错都只能试一次。"""

    if not captcha_id or not code:
        return False
    item = _captcha_store.pop(captcha_id, None)
    if item is None:
        return False
    expected, deadline = item
    if time.time() > deadline:
        return False
    return code.strip().upper() == expected


def captcha_ttl() -> int:
    return _TTL_SECONDS


# --------------------------------------------------------------------------
# 登录失败计数（懒触发风控）
# --------------------------------------------------------------------------


def _key(username: str, client_ip: str | None) -> str:
    return f"{(username or '').strip().lower()}|{client_ip or 'unknown'}"


def record_login_failure(username: str, client_ip: str | None = None) -> int:
    now = time.time()
    key = _key(username, client_ip)
    count, first_at = _fail_store.get(key, (0, now))
    if now - first_at > _FAIL_WINDOW_SECONDS:
        count, first_at = 0, now
    count += 1
    _fail_store[key] = (count, first_at)
    if len(_fail_store) > _FAIL_MAX_KEYS:
        for stale in [k for k, (_, ts) in _fail_store.items() if now - ts > _FAIL_WINDOW_SECONDS]:
            _fail_store.pop(stale, None)
    return count


def reset_login_failure(username: str, client_ip: str | None = None) -> None:
    _fail_store.pop(_key(username, client_ip), None)


def needs_captcha(username: str, client_ip: str | None = None) -> bool:
    key = _key(username, client_ip)
    item = _fail_store.get(key)
    if item is None:
        return False
    count, first_at = item
    if time.time() - first_at > _FAIL_WINDOW_SECONDS:
        _fail_store.pop(key, None)
        return False
    return count >= _FAIL_THRESHOLD


def reset_all() -> None:
    """仅供测试使用。"""

    _captcha_store.clear()
    _fail_store.clear()