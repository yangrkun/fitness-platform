"""A 档极简后台：统计、用户、动态、方案管理。"""

from datetime import date, datetime, time

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import AppError
from ..models import (
    AdminLog,
    Booking,
    DirectMessage,
    FitnessProject,
    LlmCallLog,
    Post,
    PostComment,
    TrainingPlan,
    User,
    UserProfile,
)
from ..response import ok
from ..schemas import UserDisableRequest
from ..services.admin_guard import get_admin_user
from ..utils import fmt_dt

router = APIRouter(prefix="/api/admin", tags=["后台"])


def _write_log(
    db: Session,
    admin_id: int,
    action: str,
    target_type: str,
    target_id: int,
    detail: str = "",
) -> None:
    db.add(
        AdminLog(
            admin_id=admin_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=(detail or "")[:255],
        )
    )


def _today_start() -> datetime:
    return datetime.combine(date.today(), time.min)


def _booking_status(booking: Booking, now: datetime) -> str:
    if booking.status == "pending" and booking.booking_time < now:
        return "finished"
    return booking.status


@router.get("/stats", summary="后台统计")
def stats(
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    today = _today_start()
    user_count = db.query(func.count(User.id)).scalar() or 0
    post_count = db.query(func.count(Post.id)).scalar() or 0
    plan_count = db.query(func.count(TrainingPlan.id)).scalar() or 0
    booking_count = db.query(func.count(Booking.id)).scalar() or 0
    today_new_user = (
        db.query(func.count(User.id)).filter(User.create_time >= today).scalar() or 0
    )
    today_new_post = (
        db.query(func.count(Post.id)).filter(Post.create_time >= today).scalar() or 0
    )
    direct_message_count = db.query(func.count(DirectMessage.id)).scalar() or 0
    comment_count = db.query(func.count(PostComment.id)).scalar() or 0
    today_new_booking = (
        db.query(func.count(Booking.id)).filter(Booking.create_time >= today).scalar()
        or 0
    )

    return ok(
        {
            "user_count": int(user_count),
            "post_count": int(post_count),
            "plan_count": int(plan_count),
            "booking_count": int(booking_count),
            "today_new_user": int(today_new_user),
            "today_new_post": int(today_new_post),
            "direct_message_count": int(direct_message_count),
            "comment_count": int(comment_count),
            "today_new_booking": int(today_new_booking),
        },
        "查询成功",
    )


@router.get("/bookings", summary="全站预约")
def list_bookings(
    status: str | None = Query(
        default=None, pattern="^(pending|finished|cancelled)$"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    now = datetime.now()
    query = (
        db.query(Booking, User, UserProfile)
        .join(User, User.id == Booking.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
    )
    if status == "pending":
        query = query.filter(
            Booking.status == "pending", Booking.booking_time >= now
        )
    elif status == "finished":
        query = query.filter(
            Booking.status == "pending", Booking.booking_time < now
        )
    elif status == "cancelled":
        query = query.filter(Booking.status == "cancelled")

    total = query.count()
    rows = (
        query.order_by(Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": booking.id,
            "user_id": user.id,
            "nickname": (profile.nickname if profile else "") or user.username,
            "place_name": booking.place_name,
            "place_address": booking.place_address,
            "booking_time": fmt_dt(booking.booking_time),
            "status": _booking_status(booking, now),
            "remark": booking.remark or "",
            "create_time": fmt_dt(booking.create_time),
        }
        for booking, user, profile in rows
    ]
    return ok(
        {"items": items, "total": int(total), "page": page, "page_size": page_size},
        "查询成功",
    )


@router.get("/comments", summary="全站评论")
def list_comments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(PostComment, User, UserProfile)
        .join(User, User.id == PostComment.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
    )
    total = query.count()
    rows = (
        query.order_by(PostComment.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": comment.id,
            "content": comment.content,
            "author_id": user.id,
            "username": user.username,
            "nickname": (profile.nickname if profile else "") or user.username,
            "post_id": comment.post_id,
            "parent_id": int(comment.parent_id or 0),
            "reply_to_nickname": comment.reply_to_nickname or "",
            "create_time": fmt_dt(comment.create_time),
        }
        for comment, user, profile in rows
    ]
    return ok(
        {"items": items, "total": int(total), "page": page, "page_size": page_size},
        "查询成功",
    )


@router.delete("/comments/{comment_id}", summary="删除评论")
def delete_comment(
    comment_id: int,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    comment = db.get(PostComment, comment_id)
    if comment is None:
        raise AppError(404, "评论不存在")

    post = db.get(Post, comment.post_id)
    content = (comment.content or "")[:80]
    # 删的是根评论时，把楼中楼回复降级成普通评论，不连带删除
    db.query(PostComment).filter(PostComment.parent_id == comment.id).update(
        {
            PostComment.parent_id: 0,
            PostComment.reply_to_user_id: 0,
            PostComment.reply_to_nickname: "",
        },
        synchronize_session=False,
    )
    db.delete(comment)
    db.flush()
    if post is not None:
        post.comment_count = max(0, int(post.comment_count or 0) - 1)
    _write_log(db, admin.id, "delete_comment", "comment", comment.id, content)
    db.commit()
    return ok(None, "已删除")


@router.get("/llm", summary="模型调用成本")
def llm_calls(
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(
            LlmCallLog.scene,
            func.count(LlmCallLog.id),
            func.coalesce(func.sum(LlmCallLog.total_tokens), 0),
            func.coalesce(func.avg(LlmCallLog.duration_ms), 0),
            func.coalesce(
                func.sum(case((LlmCallLog.success.is_(False), 1), else_=0)), 0
            ),
        )
        .group_by(LlmCallLog.scene)
        .order_by(LlmCallLog.scene)
        .all()
    )
    summary = [
        {
            "scene": scene,
            "call_count": int(call_count),
            "total_tokens": int(total_tokens),
            "avg_duration_ms": int(round(float(avg_duration or 0))),
            "failed_count": int(failed_count),
        }
        for scene, call_count, total_tokens, avg_duration, failed_count in rows
    ]

    logs = (
        db.query(LlmCallLog)
        .order_by(LlmCallLog.id.desc())
        .limit(20)
        .all()
    )
    return ok(
        {
            "summary": summary,
            "logs": [
                {
                    "id": log.id,
                    "scene": log.scene,
                    "model": log.model,
                    "prompt_tokens": int(log.prompt_tokens),
                    "completion_tokens": int(log.completion_tokens),
                    "total_tokens": int(log.total_tokens),
                    "duration_ms": int(log.duration_ms),
                    "success": bool(log.success),
                    "create_time": fmt_dt(log.create_time),
                }
                for log in logs
            ],
        },
        "查询成功",
    )


@router.get("/users", summary="用户列表")
def list_users(
    keyword: str = Query(default="", max_length=50),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    query = db.query(User, UserProfile).outerjoin(
        UserProfile, UserProfile.user_id == User.id
    )
    keyword = keyword.strip()
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(User.username.like(like), UserProfile.nickname.like(like))
        )

    total = query.count()
    rows = (
        query.order_by(User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    ids = [user.id for user, _profile in rows]
    project_counts: dict[int, int] = {}
    post_counts: dict[int, int] = {}
    if ids:
        project_counts = dict(
            db.query(FitnessProject.user_id, func.count(FitnessProject.id))
            .filter(FitnessProject.user_id.in_(ids))
            .group_by(FitnessProject.user_id)
            .all()
        )
        post_counts = dict(
            db.query(Post.user_id, func.count(Post.id))
            .filter(Post.user_id.in_(ids))
            .group_by(Post.user_id)
            .all()
        )

    items = []
    for user, profile in rows:
        items.append(
            {
                "id": user.id,
                "username": user.username,
                "nickname": (profile.nickname if profile else "") or user.username,
                "avatar": (profile.avatar if profile else "") or "",
                "is_admin": bool(user.is_admin),
                "disabled": bool(user.disabled),
                "create_time": fmt_dt(user.create_time),
                "project_count": int(project_counts.get(user.id, 0)),
                "post_count": int(post_counts.get(user.id, 0)),
            }
        )

    return ok(
        {"items": items, "total": int(total), "page": page, "page_size": page_size},
        "查询成功",
    )


@router.post("/users/{user_id}/disable", summary="禁用/解禁用户")
def disable_user(
    user_id: int,
    payload: UserDisableRequest,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise AppError(404, "用户不存在")
    if target.id == admin.id:
        raise AppError(400, "不能操作自己")

    target.disabled = payload.disabled
    action = "disable_user" if payload.disabled else "enable_user"
    _write_log(db, admin.id, action, "user", target.id, f"disabled={payload.disabled}")
    db.commit()
    return ok(
        {"id": target.id, "disabled": bool(target.disabled)},
        "已禁用" if payload.disabled else "已解禁",
    )


@router.get("/posts", summary="全站动态")
def list_posts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Post, User, UserProfile)
        .join(User, User.id == Post.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
    )
    total = query.count()
    rows = (
        query.order_by(Post.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = [
        {
            "id": post.id,
            "user_id": user.id,
            "username": user.username,
            "nickname": (profile.nickname if profile else "") or user.username,
            "content": post.content or "",
            "images_json": post.images_json or "[]",
            "like_count": int(post.like_count),
            "comment_count": int(post.comment_count),
            "create_time": fmt_dt(post.create_time),
        }
        for post, user, profile in rows
    ]
    return ok(
        {"items": items, "total": int(total), "page": page, "page_size": page_size},
        "查询成功",
    )


@router.delete("/posts/{post_id}", summary="删除动态")
def delete_post(
    post_id: int,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if post is None:
        raise AppError(404, "动态不存在或已删除")

    content = (post.content or "")[:80]
    db.delete(post)
    _write_log(db, admin.id, "delete_post", "post", post.id, content)
    db.commit()
    return ok(None, "已删除")


@router.get("/plans", summary="已公开方案")
def list_plans(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(TrainingPlan, User, UserProfile)
        .join(FitnessProject, FitnessProject.id == TrainingPlan.project_id)
        .join(User, User.id == FitnessProject.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .filter(TrainingPlan.is_public.is_(True))
    )
    total = query.count()
    rows = (
        query.order_by(TrainingPlan.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    plan_ids = [plan.id for plan, _user, _profile in rows]
    copied_counts: dict[int, int] = {}
    if plan_ids:
        copied_counts = dict(
            db.query(TrainingPlan.copied_from, func.count(TrainingPlan.id))
            .filter(TrainingPlan.copied_from.in_(plan_ids))
            .group_by(TrainingPlan.copied_from)
            .all()
        )

    items = [
        {
            "id": plan.id,
            "title": plan.title or "未命名方案",
            "price": float(plan.price or 0),
            "author_id": user.id,
            "username": user.username,
            "nickname": (profile.nickname if profile else "") or user.username,
            "copied_from": plan.copied_from,
            "is_original": plan.copied_from is None,
            "copied_count": int(copied_counts.get(plan.id, 0)),
            "created_at": fmt_dt(plan.created_at),
            "create_time": fmt_dt(plan.created_at),
        }
        for plan, user, profile in rows
    ]
    return ok(
        {"items": items, "total": int(total), "page": page, "page_size": page_size},
        "查询成功",
    )


@router.post("/plans/{plan_id}/unpublish", summary="下架方案")
def unpublish_plan(
    plan_id: int,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    plan = db.get(TrainingPlan, plan_id)
    if plan is None:
        raise AppError(404, "方案不存在")

    plan.is_public = False
    _write_log(db, admin.id, "unpublish_plan", "plan", plan.id, plan.title or "")
    db.commit()
    return ok(None, "已下架")
