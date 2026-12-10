from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..response import ok
from ..schemas import CommentCreateRequest, LikeRequest, PostCreateRequest
from ..services import post_service

router = APIRouter(prefix="/api/post", tags=["动态"])


@router.get("/list", summary="动态流（可按用户过滤）")
def list_posts(
    user_id: int | None = Query(default=None, gt=0),
    before_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = post_service.list_posts(
        db, user, user_id=user_id, before_id=before_id, limit=limit
    )
    return ok(data, "查询成功")


@router.get("/detail/{post_id}", summary="动态详情")
def get_post(
    post_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = post_service.get_post(db, post_id)
    liked = any(like.user_id == user.id for like in post.likes)
    return ok(post_service.serialize_post(post, user.id, liked), "查询成功")


@router.post("/create", summary="发布动态")
def create_post(
    payload: PostCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = post_service.create_post(db, user, payload.content, payload.images)
    return ok(data, "发布成功")


@router.post("/like", summary="点赞")
def like_post(
    payload: LikeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(post_service.like_post(db, user, payload.post_id), "已点赞")


@router.delete("/like", summary="取消点赞")
def unlike_post(
    post_id: int = Query(..., gt=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(post_service.unlike_post(db, user, post_id), "已取消")


@router.get("/comment/list", summary="评论列表")
def list_comments(
    post_id: int = Query(..., gt=0),
    before_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = post_service.list_comments(
        db, user, post_id=post_id, before_id=before_id, limit=limit
    )
    return ok(data, "查询成功")


@router.post("/comment", summary="发表评论")
def create_comment(
    payload: CommentCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = post_service.create_comment(
        db, user, payload.post_id, payload.content, payload.parent_id
    )
    return ok(data, "评论成功")


@router.delete("/comment/{comment_id}", summary="删除评论")
def delete_comment(
    comment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post_service.delete_comment(db, user, comment_id)
    return ok(None, "已删除")


# 动态路由放在最后：/{post_id} 会吃掉 /like、/comment 这类静态路径。
@router.delete("/{post_id}", summary="删除自己的动态")
def delete_post(
    post_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post_service.delete_post(db, user, post_id)
    return ok(None, "已删除")