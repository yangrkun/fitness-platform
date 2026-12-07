"""大模型调用的成本与耗时统计。

设计取舍：
1. 落库用独立短事务（自己开 Session），因为 llm_client 拿不到请求级 Session；
   写日志失败只警告，绝不影响业务返回。
2. token 优先用厂商返回的 usage；流式接口拿不到 usage 时退化为本地估算，
   并在 estimated 字段标记，避免把估算值当账单。
3. 统计接口是演示用的全局聚合（单用户场景），多租户时需要按 user_id 过滤。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session, sessionmaker

from .database import SessionLocal
from .models import LlmCallLog

logger = logging.getLogger(__name__)

# 测试里替换成临时库的 session 工厂
_session_factory: sessionmaker = SessionLocal


def use_session_factory(factory: sessionmaker) -> None:
    """仅供测试：把落库目标换成临时数据库。"""

    global _session_factory
    _session_factory = factory


def record_llm_call(
    *,
    scene: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    duration_ms: int,
    success: bool = True,
    estimated: bool = False,
    project_id: int | None = None,
) -> None:
    """记录一次调用；任何异常都只写日志，不向上抛。"""

    try:
        db: Session = _session_factory()
        try:
            db.add(
                LlmCallLog(
                    scene=scene,
                    model=(model or "")[:60],
                    prompt_tokens=max(0, int(prompt_tokens)),
                    completion_tokens=max(0, int(completion_tokens)),
                    total_tokens=max(0, int(prompt_tokens)) + max(0, int(completion_tokens)),
                    duration_ms=max(0, int(duration_ms)),
                    success=success,
                    estimated=estimated,
                    project_id=project_id,
                    create_time=datetime.now(),
                )
            )
            db.commit()
        finally:
            db.close()
    except Exception as exc:  # noqa: BLE001 - 统计不能影响主流程
        logger.warning("LLM 调用统计写入失败：%s", exc)


def _aggregate(db: Session, since: datetime) -> dict[str, Any]:
    calls, tokens, avg_ms = (
        db.query(
            func.count(LlmCallLog.id),
            func.coalesce(func.sum(LlmCallLog.total_tokens), 0),
            func.coalesce(func.avg(LlmCallLog.duration_ms), 0),
        )
        .filter(LlmCallLog.create_time >= since)
        .one()
    )
    estimated_calls = (
        db.query(func.count(LlmCallLog.id))
        .filter(LlmCallLog.create_time >= since, LlmCallLog.estimated.is_(True))
        .scalar()
    )
    return {
        "calls": int(calls or 0),
        "total_tokens": int(tokens or 0),
        "avg_duration_ms": int(round(float(avg_ms or 0))),
        "estimated_calls": int(estimated_calls or 0),
    }


def summarize(db: Session, days: int = 7) -> dict[str, Any]:
    """按场景聚合最近 N 天的调用量、token 与平均耗时。"""

    since = datetime.now() - timedelta(days=max(1, days))
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    scenes = (
        db.query(
            LlmCallLog.scene,
            func.count(LlmCallLog.id),
            func.coalesce(func.sum(LlmCallLog.total_tokens), 0),
            func.coalesce(func.avg(LlmCallLog.duration_ms), 0),
        )
        .filter(LlmCallLog.create_time >= since)
        .group_by(LlmCallLog.scene)
        .all()
    )

    return {
        "range_days": days,
        "window": _aggregate(db, since),
        "today": _aggregate(db, today_start),
        "by_scene": [
            {
                "scene": scene,
                "calls": int(calls or 0),
                "tokens": int(tokens or 0),
                "avg_duration_ms": int(round(float(avg_ms or 0))),
            }
            for scene, calls, tokens, avg_ms in sorted(scenes, key=lambda item: -item[1])
        ],
    }