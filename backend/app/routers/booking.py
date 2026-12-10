from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..errors import AppError
from ..models import Booking, User
from ..response import ok
from ..schemas import BookingCreateRequest
from ..utils import fmt_dt

router = APIRouter(prefix="/api", tags=["预约"])


def _normalize_time(value: datetime) -> datetime:
    """前端 datetime-local 不带时区；若带了时区，转成本地时间后统一按 naive 比较。"""

    if value.tzinfo is not None:
        return value.astimezone().replace(tzinfo=None)
    return value


def _serialize(booking: Booking, now: datetime) -> dict:
    status = booking.status
    # 过期只影响展示，不改库：没有定时任务也能让「待使用」自动变「已使用」。
    if status == "pending" and booking.booking_time < now:
        status = "finished"
    return {
        "id": booking.id,
        "place_id": booking.place_id,
        "place_name": booking.place_name,
        "place_address": booking.place_address,
        "place_lng": booking.place_lng,
        "place_lat": booking.place_lat,
        "booking_time": fmt_dt(booking.booking_time),
        "status": status,
        "remark": booking.remark or "",
        "create_time": fmt_dt(booking.create_time),
    }


@router.post("/booking", summary="创建预约")
def create_booking(
    payload: BookingCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking_time = _normalize_time(payload.booking_time)
    now = datetime.now()
    if booking_time < now:
        raise AppError(400, "预约时间已过")

    # 同一用户、同一场馆、同一天只允许一条待使用预约。
    day_start = booking_time.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    duplicated = (
        db.query(Booking.id)
        .filter(
            Booking.user_id == current_user.id,
            Booking.place_id == payload.place_id,
            Booking.status == "pending",
            Booking.booking_time >= day_start,
            Booking.booking_time < day_end,
        )
        .first()
    )
    if duplicated:
        raise AppError(409, "这天已经约过了")

    booking = Booking(
        user_id=current_user.id,
        place_id=payload.place_id,
        place_name=payload.place_name,
        place_address=payload.place_address,
        place_lng=payload.place_lng,
        place_lat=payload.place_lat,
        booking_time=booking_time,
        status="pending",
        remark=payload.remark or None,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return ok(_serialize(booking, now), "预约成功")


@router.get("/booking/mine", summary="我的预约")
def my_bookings(
    before_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Booking).filter(Booking.user_id == current_user.id)
    if before_id:
        query = query.filter(Booking.id < before_id)

    rows = query.order_by(Booking.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    now = datetime.now()
    return ok(
        {
            "items": [_serialize(booking, now) for booking in rows],
            "has_more": has_more,
        },
        "查询成功",
    )


@router.post("/booking/{booking_id}/cancel", summary="取消预约")
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = db.get(Booking, booking_id)
    # 别人的预约按不存在处理，不暴露记录是否存在。
    if booking is None or booking.user_id != current_user.id:
        raise AppError(404, "预约不存在")
    if booking.status != "pending":
        raise AppError(400, "只有待使用的预约可以取消")

    booking.status = "cancelled"
    db.commit()
    db.refresh(booking)
    return ok(_serialize(booking, datetime.now()), "已取消预约")
