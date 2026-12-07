from fastapi import APIRouter

from ..response import ok
from ..services.captcha import captcha_ttl, create_captcha

router = APIRouter(prefix="/api", tags=["验证码"])


@router.get("/captcha", summary="获取图形验证码")
def get_captcha():
    """返回一次性验证码图片（base64 PNG）与其 id，有效期 120 秒。"""

    item = create_captcha()
    return ok(
        {
            "captcha_id": item.captcha_id,
            "image": item.image,
            "expires_in": captcha_ttl(),
        }
    )