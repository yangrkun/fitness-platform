from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import ChatHistory, User
from ..response import ok
from ..schemas import ChatSendRequest
from ..services.chat_service import send_chat_message
from ..services.project_service import get_owned_project
from ..utils import fmt_dt

router = APIRouter(prefix="/api/chat", tags=["AI 对话"])


@router.get("/history", summary="获取项目对话历史")
def get_history(
    project_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, project_id)
    messages = (
        db.query(ChatHistory)
        .filter(ChatHistory.project_id == project.id)
        .order_by(ChatHistory.id.asc())
        .all()
    )
    data = [
        {
            "id": message.id,
            "role": message.role,
            "content": message.content,
            "create_time": fmt_dt(message.create_time),
        }
        for message in messages
    ]
    return ok(data, "查询成功")


@router.post("/send", summary="发送消息（RAG + LLM）")
def send_message(
    payload: ChatSendRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, current_user.id, payload.project_id)
    ai_content = send_chat_message(db, project, payload.user_message)
    return ok({"ai_content": ai_content}, "请求成功")
