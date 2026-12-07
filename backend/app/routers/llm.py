from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import metrics
from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..response import ok

router = APIRouter(prefix="/api/llm", tags=["成本统计"])


@router.get("/stats", summary="大模型调用量与 token 消耗统计")
def llm_stats(
    days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 演示版是全局聚合（单租户）；多用户上线要按 user_id 过滤
    return ok(metrics.summarize(db, days), "查询成功")