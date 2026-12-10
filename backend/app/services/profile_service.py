"""个人主页资料与统计数据。

资料单独放在 user_profile 表：create_all 只会补建缺失的表，不会给已有 user 表加列，
所以早期账号（包括 demo）不需要手工 ALTER 也能直接有主页。
"""

from datetime import date, datetime, time, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import (
    FitnessProject,
    PlanCheckin,
    Post,
    TrainingPlan,
    TrainingPlanDay,
    TrainingPlanItem,
    User,
    UserFollow,
    UserProfile,
)
from ..utils import fmt_dt

DEFAULT_BIO = ""


def ensure_profile(db: Session, user: User) -> UserProfile:
    """没有资料时按用户名补一份，保证任何账号都能打开主页。"""

    if user.profile is not None:
        return user.profile

    profile = UserProfile(user_id=user.id, nickname=user.username, bio=DEFAULT_BIO)
    db.add(profile)
    db.flush()
    return profile


def current_week_start() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday())


def _week_checkin_count(db: Session, user_id: int) -> int:
    monday = datetime.combine(current_week_start(), time.min)
    return (
        db.query(func.count(PlanCheckin.id))
        .join(TrainingPlanItem, PlanCheckin.item_id == TrainingPlanItem.id)
        .join(TrainingPlanDay, TrainingPlanItem.day_id == TrainingPlanDay.id)
        .join(TrainingPlan, TrainingPlanDay.plan_id == TrainingPlan.id)
        .join(FitnessProject, TrainingPlan.project_id == FitnessProject.id)
        .filter(
            FitnessProject.user_id == user_id,
            PlanCheckin.completed_at >= monday,
        )
        .scalar()
        or 0
    )


def build_profile(db: Session, user: User, viewer: User) -> dict:
    profile = ensure_profile(db, user)

    post_count = (
        db.query(func.count(Post.id)).filter(Post.user_id == user.id).scalar() or 0
    )
    like_received = (
        db.query(func.coalesce(func.sum(Post.like_count), 0))
        .filter(Post.user_id == user.id)
        .scalar()
        or 0
    )
    following_count = (
        db.query(func.count(UserFollow.id))
        .filter(UserFollow.follower_id == user.id)
        .scalar()
        or 0
    )
    follower_count = (
        db.query(func.count(UserFollow.id))
        .filter(UserFollow.followee_id == user.id)
        .scalar()
        or 0
    )

    is_me = viewer.id == user.id
    is_following = False
    if not is_me:
        is_following = (
            db.query(UserFollow.id)
            .filter(
                UserFollow.follower_id == viewer.id,
                UserFollow.followee_id == user.id,
            )
            .first()
            is not None
        )

    payload = {
        "id": user.id,
        "username": user.username,
        "nickname": profile.nickname or user.username,
        "avatar": profile.avatar or "",
        "bio": profile.bio or "",
        "join_time": user.create_time.strftime("%Y-%m-%d") if user.create_time else None,
        "post_count": int(post_count),
        "like_received": int(like_received),
        "following_count": int(following_count),
        "follower_count": int(follower_count),
        "is_following": is_following,
        "is_me": is_me,
    }

    # 训练数据属于私人信息，只在本人主页出现。
    if is_me:
        payload["is_admin"] = bool(user.is_admin)
        payload["project_count"] = (
            db.query(func.count(FitnessProject.id))
            .filter(FitnessProject.user_id == user.id)
            .scalar()
            or 0
        )
        payload["week_checkins"] = _week_checkin_count(db, user.id)

    db.commit()
    return payload


def update_profile(
    db: Session, user: User, nickname: str, bio: str, avatar: str
) -> dict:
    profile = ensure_profile(db, user)
    profile.nickname = nickname
    profile.bio = bio
    profile.avatar = avatar
    profile.update_time = datetime.now()
    db.commit()
    return {
        "id": user.id,
        "username": user.username,
        "nickname": profile.nickname,
        "avatar": profile.avatar,
        "bio": profile.bio,
        "update_time": fmt_dt(profile.update_time),
    }