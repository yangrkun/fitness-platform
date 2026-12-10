"""社区动态：列表、发布、点赞、评论。

计数字段（like_count / comment_count）在写入时与明细表同一事务更新，
列表页因此不需要 GROUP BY，也避免 N+1。
"""

import json

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from ..errors import AppError
from ..models import Post, PostComment, PostLike, User
from ..utils import fmt_dt
from .access import assert_owner


def _parse_images(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return [str(item) for item in data if isinstance(item, str)]


def _author(user: User | None) -> dict:
    if user is None:
        return {"id": 0, "username": "", "nickname": "已注销用户", "avatar": ""}
    profile = user.profile
    nickname = (profile.nickname if profile and profile.nickname else "") or user.username
    avatar = (profile.avatar if profile and profile.avatar else "") or ""
    return {
        "id": user.id,
        "username": user.username,
        "nickname": nickname,
        "avatar": avatar,
    }


def serialize_post(post: Post, viewer_id: int, liked: bool = False) -> dict:
    return {
        "id": post.id,
        "content": post.content or "",
        "images": _parse_images(post.images_json),
        "author": _author(post.user),
        "like_count": post.like_count,
        "comment_count": post.comment_count,
        "liked": bool(liked),
        "is_mine": post.user_id == viewer_id,
        "create_time": fmt_dt(post.create_time),
    }


def serialize_comment(comment: PostComment, viewer_id: int, post_owner_id: int) -> dict:
    return {
        "id": comment.id,
        "post_id": comment.post_id,
        "content": comment.content,
        "author": _author(comment.user),
        "can_delete": comment.user_id == viewer_id or post_owner_id == viewer_id,
        "create_time": fmt_dt(comment.create_time),
        "parent_id": comment.parent_id or 0,
        "reply_to_nickname": comment.reply_to_nickname or "",
    }


def _base_query(db: Session):
    return db.query(Post).options(joinedload(Post.user).joinedload(User.profile))


def get_post(db: Session, post_id: int) -> Post:
    post = _base_query(db).filter(Post.id == post_id).first()
    if not post:
        raise AppError(404, "动态不存在或已删除")
    return post


def list_posts(
    db: Session,
    viewer: User,
    user_id: int | None = None,
    before_id: int | None = None,
    limit: int = 20,
) -> dict:
    limit = max(1, min(limit, 50))
    query = _base_query(db)
    if user_id:
        query = query.filter(Post.user_id == user_id)
    if before_id:
        query = query.filter(Post.id < before_id)

    rows = query.order_by(Post.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]

    liked_ids: set[int] = set()
    if rows:
        liked_ids = {
            row[0]
            for row in db.query(PostLike.post_id)
            .filter(
                PostLike.user_id == viewer.id,
                PostLike.post_id.in_([post.id for post in rows]),
            )
            .all()
        }

    return {
        "items": [
            serialize_post(post, viewer.id, post.id in liked_ids) for post in rows
        ],
        "has_more": has_more,
    }


def create_post(db: Session, user: User, content: str, images: list[str]) -> dict:
    post = Post(
        user_id=user.id,
        content=content,
        images_json=json.dumps(images, ensure_ascii=False),
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    # commit 后关系已过期，重新按带 author 的查询取一次，返回体才带作者资料。
    return serialize_post(get_post(db, post.id), user.id, False)


def delete_post(db: Session, user: User, post_id: int) -> None:
    post = get_post(db, post_id)
    # hide=True：删别人的动态按 404 处理，不暴露该动态是否存在。
    assert_owner(post, user.id, hide=True)
    db.delete(post)
    db.commit()


def like_post(db: Session, user: User, post_id: int) -> dict:
    post = get_post(db, post_id)
    exists = (
        db.query(PostLike.id)
        .filter(PostLike.post_id == post_id, PostLike.user_id == user.id)
        .first()
    )
    if not exists:
        db.add(PostLike(post_id=post_id, user_id=user.id))
        db.flush()
    post.like_count = (
        db.query(func.count(PostLike.id)).filter(PostLike.post_id == post_id).scalar()
        or 0
    )
    db.commit()
    return {"post_id": post_id, "liked": True, "like_count": post.like_count}


def unlike_post(db: Session, user: User, post_id: int) -> dict:
    post = get_post(db, post_id)
    db.query(PostLike).filter(
        PostLike.post_id == post_id, PostLike.user_id == user.id
    ).delete(synchronize_session=False)
    db.flush()
    post.like_count = (
        db.query(func.count(PostLike.id)).filter(PostLike.post_id == post_id).scalar()
        or 0
    )
    db.commit()
    return {"post_id": post_id, "liked": False, "like_count": post.like_count}


def list_comments(
    db: Session,
    viewer: User,
    post_id: int,
    before_id: int | None = None,
    limit: int = 50,
) -> dict:
    post = get_post(db, post_id)
    limit = max(1, min(limit, 100))

    query = (
        db.query(PostComment)
        .options(joinedload(PostComment.user).joinedload(User.profile))
        .filter(PostComment.post_id == post_id)
    )
    if before_id:
        query = query.filter(PostComment.id < before_id)

    rows = query.order_by(PostComment.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]

    return {
        "items": [
            serialize_comment(comment, viewer.id, post.user_id)
            for comment in reversed(rows)
        ],
        "has_more": has_more,
    }


def create_comment(
    db: Session, user: User, post_id: int, content: str, parent_id: int = 0
) -> dict:
    post = get_post(db, post_id)

    root_id = 0
    reply_to_user_id = 0
    reply_to_nickname = ""
    if parent_id:
        parent = db.get(PostComment, parent_id)
        if not parent or parent.post_id != post_id:
            raise AppError(404, "被回复的评论不存在")
        # 只做一层楼中楼：回复「回复」时，归属仍挂到根评论上，
        # 但 record 真正被回复的人，前端才能显示「回复 @某某」。
        root_id = parent.parent_id or parent.id
        reply_to_user_id = parent.user_id
        replied = parent.user
        if replied is not None:
            reply_to_nickname = (replied.profile.nickname if replied.profile else "") or replied.username

    comment = PostComment(
        post_id=post_id,
        user_id=user.id,
        content=content,
        parent_id=root_id,
        reply_to_user_id=reply_to_user_id,
        reply_to_nickname=reply_to_nickname,
    )
    db.add(comment)
    db.flush()
    post.comment_count = (
        db.query(func.count(PostComment.id))
        .filter(PostComment.post_id == post_id)
        .scalar()
        or 0
    )
    db.commit()

    comment = (
        db.query(PostComment)
        .options(joinedload(PostComment.user).joinedload(User.profile))
        .filter(PostComment.id == comment.id)
        .first()
    )
    return serialize_comment(comment, user.id, post.user_id)


def delete_comment(db: Session, user: User, comment_id: int) -> None:
    comment = db.get(PostComment, comment_id)
    if not comment:
        raise AppError(404, "评论不存在")

    # 允许两类人删除：评论作者本人、动态作者。
    # 其余情况统一返回 404 而不是 403：社交模块不向调用方暴露评论是否存在，
    # 这是既定产品语义，不要"顺手统一"成 403。
    post = db.get(Post, comment.post_id)
    if comment.user_id == user.id:
        pass
    elif post is not None and post.user_id == user.id:
        pass
    else:
        raise AppError(404, "评论不存在")

    post_id = comment.post_id
    db.delete(comment)
    db.flush()
    if post is not None:
        post.comment_count = (
            db.query(func.count(PostComment.id))
            .filter(PostComment.post_id == post_id)
            .scalar()
            or 0
        )
    db.commit()