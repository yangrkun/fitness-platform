from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, case, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..errors import AppError
from ..models import DirectMessage, User, UserFollow, UserProfile
from ..response import ok
from ..schemas import MessageSendRequest
from ..utils import fmt_dt

router = APIRouter(prefix="/api", tags=["关注"])


def _get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "用户不存在")
    return user


def _counts(db: Session, follower_id: int, followee_id: int) -> dict:
    """返回「我关注了多少人」和「对方有多少粉丝」，前端直接更新数字。"""
    following_count = (
        db.query(func.count(UserFollow.id))
        .filter(UserFollow.follower_id == follower_id)
        .scalar()
        or 0
    )
    follower_count = (
        db.query(func.count(UserFollow.id))
        .filter(UserFollow.followee_id == followee_id)
        .scalar()
        or 0
    )
    return {
        "following_count": int(following_count),
        "follower_count": int(follower_count),
    }


def _serialize_relation(
    follow: UserFollow,
    user: User,
    profile: UserProfile | None,
    followed_ids: set[int],
) -> dict:
    nickname = (profile.nickname if profile and profile.nickname else "") or user.username
    avatar = (profile.avatar if profile and profile.avatar else "") or ""
    bio = (profile.bio if profile and profile.bio else "") or ""
    return {
        "follow_id": follow.id,
        "user_id": user.id,
        "username": user.username,
        "nickname": nickname,
        "avatar": avatar,
        "bio": bio[:50],
        "is_following": user.id in followed_ids,
    }


def _list_relations(
    db: Session,
    viewer: User,
    target_user_id: int,
    *,
    direction: str,
    before_id: int | None,
    limit: int,
) -> dict:
    """direction='following' 查 target 关注了谁；'followers' 查谁关注了 target。"""
    if direction == "following":
        related_user_id = UserFollow.followee_id
        filter_column = UserFollow.follower_id
    else:
        related_user_id = UserFollow.follower_id
        filter_column = UserFollow.followee_id

    query = (
        db.query(UserFollow, User, UserProfile)
        .join(User, User.id == related_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .filter(filter_column == target_user_id)
    )
    if before_id:
        query = query.filter(UserFollow.id < before_id)

    rows = query.order_by(UserFollow.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]

    related_ids = [user.id for _follow, user, _profile in rows]
    followed_ids: set[int] = set()
    if related_ids:
        followed_ids = {
            row[0]
            for row in db.query(UserFollow.followee_id)
            .filter(
                UserFollow.follower_id == viewer.id,
                UserFollow.followee_id.in_(related_ids),
            )
            .all()
        }

    items = [
        _serialize_relation(follow, user, profile, followed_ids)
        for follow, user, profile in rows
    ]
    return {"items": items, "has_more": has_more}


@router.post("/follow/{user_id}", summary="关注用户")
def follow(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if user_id == current_user.id:
        raise AppError(400, "不能关注自己")
    _get_user(db, user_id)

    try:
        db.add(UserFollow(follower_id=current_user.id, followee_id=user_id))
        db.commit()
    except IntegrityError:
        # 唯一键 uk_user_follow_pair 兜底：重复关注保持幂等，不先查后插。
        db.rollback()

    data = {"user_id": user_id, **_counts(db, current_user.id, user_id)}
    return ok(data, "已关注")


@router.delete("/follow/{user_id}", summary="取消关注")
def unfollow(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(UserFollow).filter(
        UserFollow.follower_id == current_user.id,
        UserFollow.followee_id == user_id,
    ).delete(synchronize_session=False)
    db.commit()

    data = {"user_id": user_id, **_counts(db, current_user.id, user_id)}
    return ok(data, "已取关")


@router.get("/follow/following", summary="某人关注了谁")
def following(
    user_id: int = Query(..., gt=0),
    before_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_user(db, user_id)
    data = _list_relations(
        db,
        current_user,
        user_id,
        direction="following",
        before_id=before_id,
        limit=limit,
    )
    return ok(data, "查询成功")


@router.get("/follow/followers", summary="谁的粉丝")
def followers(
    user_id: int = Query(..., gt=0),
    before_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_user(db, user_id)
    data = _list_relations(
        db,
        current_user,
        user_id,
        direction="followers",
        before_id=before_id,
        limit=limit,
    )
    return ok(data, "查询成功")


# ---------------------------------------------------------------------------
# 私信
# ---------------------------------------------------------------------------


def _serialize_message(message: DirectMessage, viewer_id: int) -> dict:
    return {
        "id": message.id,
        "from_user_id": message.from_user_id,
        "to_user_id": message.to_user_id,
        "content": message.content,
        "is_read": bool(message.is_read),
        "create_time": fmt_dt(message.create_time),
        "is_mine": message.from_user_id == viewer_id,
    }


@router.get("/message/conversations", summary="会话列表")
def conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    me = current_user.id
    partner_id = case(
        (DirectMessage.from_user_id == me, DirectMessage.to_user_id),
        else_=DirectMessage.from_user_id,
    ).label("partner_id")
    unread_count = func.sum(
        case(
            (
                and_(
                    DirectMessage.to_user_id == me,
                    DirectMessage.is_read.is_(False),
                ),
                1,
            ),
            else_=0,
        )
    ).label("unread_count")

    aggregated = (
        db.query(
            partner_id,
            func.max(DirectMessage.id).label("last_id"),
            unread_count,
        )
        .filter(
            or_(
                DirectMessage.from_user_id == me,
                DirectMessage.to_user_id == me,
            )
        )
        .group_by(partner_id)
        .subquery()
    )

    rows = (
        db.query(
            aggregated.c.partner_id,
            aggregated.c.unread_count,
            DirectMessage,
            User,
            UserProfile,
        )
        .join(DirectMessage, DirectMessage.id == aggregated.c.last_id)
        .join(User, User.id == aggregated.c.partner_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .order_by(DirectMessage.id.desc())
        .all()
    )

    items = []
    for _partner_id, unread, last_message, partner, profile in rows:
        nickname = (
            (profile.nickname if profile and profile.nickname else "")
            or partner.username
        )
        avatar = (profile.avatar if profile and profile.avatar else "") or ""
        items.append(
            {
                "user_id": partner.id,
                "username": partner.username,
                "nickname": nickname,
                "avatar": avatar,
                "last_message": (last_message.content or "")[:40],
                "last_time": fmt_dt(last_message.create_time),
                "unread_count": int(unread or 0),
            }
        )
    return ok({"items": items}, "查询成功")


@router.get("/message/with/{user_id}", summary="与某人的消息")
def messages_with(
    user_id: int,
    before_id: int | None = Query(default=None, gt=0),
    after_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_user(db, user_id)
    me = current_user.id

    query = db.query(DirectMessage).filter(
        or_(
            and_(
                DirectMessage.from_user_id == me,
                DirectMessage.to_user_id == user_id,
            ),
            and_(
                DirectMessage.from_user_id == user_id,
                DirectMessage.to_user_id == me,
            ),
        )
    )
    if before_id:
        query = query.filter(DirectMessage.id < before_id)
    if after_id:
        query = query.filter(DirectMessage.id > after_id)

    rows = query.order_by(DirectMessage.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    items = [_serialize_message(message, me) for message in rows]
    return ok({"items": items, "has_more": has_more}, "查询成功")


@router.post("/message/send", summary="发送私信")
def send_message(
    payload: MessageSendRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.to_user_id == current_user.id:
        raise AppError(400, "不能给自己发私信")
    _get_user(db, payload.to_user_id)

    content = payload.content.strip()
    if not content:
        raise AppError(400, "消息内容不能为空")
    if len(content) > 500:
        raise AppError(400, "消息内容不能超过 500 字")

    message = DirectMessage(
        from_user_id=current_user.id,
        to_user_id=payload.to_user_id,
        content=content,
        is_read=False,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return ok(
        {"id": message.id, "create_time": fmt_dt(message.create_time)},
        "发送成功",
    )


@router.post("/message/read/{user_id}", summary="标记某人的消息已读")
def read_messages(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    updated = (
        db.query(DirectMessage)
        .filter(
            DirectMessage.from_user_id == user_id,
            DirectMessage.to_user_id == current_user.id,
            DirectMessage.is_read.is_(False),
        )
        .update({DirectMessage.is_read: True}, synchronize_session=False)
    )
    db.commit()
    return ok({"updated": int(updated)}, "已标记已读")


@router.get("/message/unread-count", summary="总未读数")
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = (
        db.query(func.count(DirectMessage.id))
        .filter(
            DirectMessage.to_user_id == current_user.id,
            DirectMessage.is_read.is_(False),
        )
        .scalar()
        or 0
    )
    return ok({"unread_count": int(count)}, "查询成功")
