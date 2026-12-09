"""动态配图上传。

只收常见位图，统一转成 JPEG 并限制长边，避免把手机原图（几 MB 到十几 MB）
原样塞进磁盘；文件名用 uuid，杜绝路径穿越与重名覆盖。
"""

from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import settings
from ..deps import get_current_user
from ..errors import AppError
from ..models import User
from ..response import ok

router = APIRouter(prefix="/api/upload", tags=["上传"])

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP"}


@router.post("/image", summary="上传动态图片")
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    limit = max(1, settings.upload_max_mb) * 1024 * 1024
    raw = await file.read(limit + 1)
    if not raw:
        raise AppError(400, "请选择一张图片")
    if len(raw) > limit:
        raise AppError(400, f"图片不能超过 {settings.upload_max_mb}MB")

    try:
        probe = Image.open(BytesIO(raw))
        probe.verify()
        image_format = (probe.format or "").upper()
        if image_format not in ALLOWED_FORMATS:
            raise AppError(400, "仅支持 JPG / PNG / WEBP 图片")
        image = Image.open(BytesIO(raw))
        image = ImageOps.exif_transpose(image)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError):
        raise AppError(400, "图片已损坏或格式不受支持")

    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        canvas = Image.new("RGB", image.size, (255, 255, 255))
        canvas.paste(image, mask=image.split()[-1])
        image = canvas
    else:
        image = image.convert("RGB")

    image.thumbnail((settings.upload_max_side, settings.upload_max_side))

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4().hex}.jpg"
    image.save(upload_dir / name, "JPEG", quality=86, optimize=True)

    return ok(
        {
            "url": f"/api/uploads/{name}",
            "width": image.width,
            "height": image.height,
        },
        "上传成功",
    )