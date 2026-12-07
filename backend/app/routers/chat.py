import json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import ChatHistory, User
from ..response import ok
from ..schemas import ChatSendRequest
from ..services.chat_service import (
    ensure_llm_configured,
    prepare_stream_messages,
    send_chat_message,
    stream_chat_events,
)
from ..services.project_service import get_owned_project
from ..utils import fmt_dt

router = APIRouter(prefix="/api/chat", tags=["AI 对话"])


def _parse_references(raw: str | None) -> list[dict]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


@router.get("/history", summary="获取项目对话历史（按 id 倒序分页，返回时正序）")
def get_history(
    project_id: int = Query(..., gt=0),
    limit: int = Query(default=50, ge=1, le=200),
    before_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, project_id)

    # 倒序取"最新的一页"，再翻转成时间正序返回，前端直接追加即可。
    query = db.query(ChatHistory).filter(ChatHistory.project_id == project.id)
    if before_id is not None:
        query = query.filter(ChatHistory.id < before_id)
    rows = query.order_by(ChatHistory.id.desc()).limit(limit + 1).all()

    has_more = len(rows) > limit
    page = list(reversed(rows[:limit]))

    data = [
        {
            "id": message.id,
            "role": message.role,
            "content": message.content,
            "references": _parse_references(message.references_json),
            "create_time": fmt_dt(message.create_time),
        }
        for message in page
    ]
    return ok({"items": data, "has_more": has_more}, "查询成功")


@router.post("/send", summary="发送消息（RAG + LLM）")
def send_message(
    payload: ChatSendRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, payload.project_id)

    if not payload.stream:
        ai_content, references = send_chat_message(
            db, project, payload.user_message
        )
        return ok(
            {"ai_content": ai_content, "references": references},
            "请求成功",
        )

    ensure_llm_configured()
    messages, references = prepare_stream_messages(
        db, project, payload.user_message
    )
    project_id = project.id
    user_message = payload.user_message

    # 流式响应期间不再持有请求级 Session；生成器只用下面的纯数据。
    db.close()

    return StreamingResponse(
        stream_chat_events(messages, project_id, user_message, references),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
