import asyncio
import json
import logging
import re
import time

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal
from ..errors import AppError, LLMError, LLMStreamError, RAGError
from ..metrics import record_llm_call
from ..models import ChatHistory, FitnessProject
from ..utils import estimate_tokens as _estimate_tokens
from .llm_client import chat_completion, stream_chat
from .rag import retrieve_with_evidence

logger = logging.getLogger(__name__)

WELCOME_INSTRUCTION = (
    "用户刚刚创建了健身项目「{project_name}」。请以专属私人教练的身份，"
    "输出一段简洁友好的欢迎语：\n"
    "1. 结合用户档案用一句话说明你已了解用户的情况；\n"
    "2. 介绍你可以帮他制定训练计划、饮食方案和给出安全注意事项；\n"
    "3. 主动提出可以从哪个方向开始；\n"
    "4. 结尾附上安全免责提示。\n"
    "控制在 200 字以内，不要输出完整训练计划。"
)

FALLBACK_WELCOME = """你好，我是你的专属 AI 私人教练，已经读完「{project_name}」项目的档案。

接下来我可以帮你：
1. 制定贴合目标与器械条件的训练计划；
2. 结合忌口与作息安排饮食方案；
3. 根据伤病情况提示动作替代与安全注意事项。

我们可以先从一份未来一周的训练计划开始，你想先练哪个方向？

> ⚠️ 本方案仅作参考，不能替代医生、专业营养师；身体出现刺痛立刻停止训练。"""

RAG_PREFIX = """【参考知识库】
以下是从公共健身知识库检索到的片段，可作为动作标准、训练安排和营养建议的参考；若与用户档案冲突，以用户档案与安全要求为准：
"""

RAG_SUFFIX = """

【用户问题】
"""

CONTEXT_OMIT_NOTICE = (
    "（提示：更早的 {count} 条历史对话因上下文长度限制已省略；"
    "如需回顾，请引导用户简要复述关键信息。）"
)

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def estimate_tokens(text: str) -> int:
    """兼容旧引用：真正的实现在 app.utils，这里只是转出。"""

    return _estimate_tokens(text)


def build_history_messages(
    history: list,
    budget: int | None = None,
    keep_recent: int | None = None,
) -> tuple[list[dict[str, str]], int]:
    """把历史对话裁剪到 token 预算内。

    规则：最近 keep_recent 条无条件保留；再在预算内从新到旧尽量多保留；
    更早的消息丢弃，并返回丢弃条数用于在 system_prompt 里提示。
    """

    normalized: list[dict[str, str]] = []
    for item in history:
        if item.role not in ("user", "assistant") or not item.content:
            continue
        normalized.append(
            {
                "role": item.role,
                "content": (
                    strip_disclaimer_blocks(item.content)
                    if item.role == "assistant"
                    else item.content
                ),
            }
        )

    total = len(normalized)
    if total == 0:
        return [], 0

    limit = settings.context_max_tokens if budget is None else budget
    recent = settings.context_keep_recent if keep_recent is None else keep_recent
    recent = max(0, min(recent, total))

    start = total - recent
    used = sum(estimate_tokens(item["content"]) for item in normalized[start:])
    while start > 0:
        cost = estimate_tokens(normalized[start - 1]["content"])
        if used + cost > limit and start < total:
            break
        start -= 1
        used += cost

    return normalized[start:], start


def _messages_prefix(system_prompt: str, omitted: int) -> list[dict[str, str]]:
    if omitted > 0:
        system_prompt = f"{system_prompt}\n\n{CONTEXT_OMIT_NOTICE.format(count=omitted)}"
    return [{"role": "system", "content": system_prompt}]


_DISCLAIMER_REFERENCE_HINTS = ("参考", "仅供")
_DISCLAIMER_MEDICAL_HINTS = ("医生", "医师", "营养师", "营养", "就医", "医院")
_DISCLAIMER_SAFETY_HINTS = (
    "不能替代",
    "不可替代",
    "请就医",
    "及时就医",
    "就医",
    "咨询医生",
    "遵医嘱",
    "如有不适",
)

_DISCLAIMER_PARAGRAPH_MAX_CHARS = 120
_BLANK_LINE_RE = re.compile(r"\r?\n[ \t]*\r?\n+")


def _normalize_disclaimer_text(text: str) -> str:
    """免责声明判断前去掉所有空白，避免模型拆行或加空格导致漏判。"""
    return re.sub(r"\s+", "", text or "")


def _disclaimer_hits(text: str) -> tuple[bool, bool, bool]:
    normalized = _normalize_disclaimer_text(text)
    return (
        any(hint in normalized for hint in _DISCLAIMER_REFERENCE_HINTS),
        any(hint in normalized for hint in _DISCLAIMER_MEDICAL_HINTS),
        any(hint in normalized for hint in _DISCLAIMER_SAFETY_HINTS),
    )


def _is_disclaimer_paragraph(paragraph: str) -> bool:
    """保守识别独立免责声明段落；普通引用块和正文不会被误删。"""
    text = (paragraph or "").strip()
    if not text:
        return False

    normalized = _normalize_disclaimer_text(text)
    standard = _normalize_disclaimer_text(settings.disclaimer)
    has_reference, has_medical, has_safety = _disclaimer_hits(text)

    # 引用块必须带有明确的安全动作（如“不能替代”“及时就医”），
    # 或完整命中标准免责声明；仅出现“参考医生建议”这类普通引用不剥离。
    if text.startswith(">"):
        return has_safety or bool(standard and standard in normalized)

    # 非引用块只处理短独立段落，且必须三组关键词同时命中。
    return (
        len(text) <= _DISCLAIMER_PARAGRAPH_MAX_CHARS
        and has_reference
        and has_medical
        and has_safety
    )


def _paragraph_segments(text: str) -> list[tuple[str, str]]:
    """按空行切段，保留每段后面的原始分隔符，便于删段后不改写正文。"""
    segments: list[tuple[str, str]] = []
    position = 0
    for match in _BLANK_LINE_RE.finditer(text):
        segments.append((text[position : match.start()], match.group(0)))
        position = match.end()
    segments.append((text[position:], ""))
    return segments


def strip_disclaimer_blocks(content: str) -> str:
    """从 assistant 历史正文中剥离免责声明段落；剥离后为空则保留原文。"""

    original = content or ""
    kept: list[str] = []
    removed = False
    for paragraph, separator in _paragraph_segments(original):
        if paragraph.strip() and _is_disclaimer_paragraph(paragraph):
            removed = True
            continue
        kept.append(f"{paragraph}{separator}")

    if not removed:
        return original

    cleaned = "".join(kept).strip()
    return cleaned if cleaned else original


def ensure_disclaimer(content: str) -> str:
    """保证最终回复恰好包含一份免责声明，不移动、不改写其余正文。"""

    text = (content or "").strip()
    if not text:
        return f"> ⚠️ {settings.disclaimer}"

    segments = _paragraph_segments(text)
    hit_indexes = [
        index
        for index, (paragraph, _) in enumerate(segments)
        if paragraph.strip() and _is_disclaimer_paragraph(paragraph)
    ]

    if not hit_indexes:
        return f"{text}\n\n> ⚠️ {settings.disclaimer}"

    if len(hit_indexes) == 1:
        return text

    # 多份时只保留最后一份；删除前面的重复段，其余正文保持原样。
    drop_indexes = set(hit_indexes[:-1])
    kept = [
        f"{paragraph}{separator}"
        for index, (paragraph, separator) in enumerate(segments)
        if index not in drop_indexes
    ]
    cleaned = "".join(kept).strip()
    return cleaned if cleaned else text


def build_welcome_message(project: FitnessProject) -> str:
    """新建项目时自动生成欢迎语；大模型异常时使用兜底文案，不阻断建项目。"""

    messages = [
        {"role": "system", "content": project.system_prompt},
        {
            "role": "user",
            "content": WELCOME_INSTRUCTION.format(project_name=project.project_name),
        },
    ]
    try:
        content = chat_completion(
            messages, temperature=0.7, scene="welcome", project_id=project.id
        )
    except Exception as exc:  # noqa: BLE001 - 欢迎语失败不能阻断建项目
        logger.warning("欢迎语生成失败，使用兜底文案：%s", exc)
        content = FALLBACK_WELCOME.format(project_name=project.project_name)
    return ensure_disclaimer(content)


def _build_rag_block(snippets: list[str]) -> str:
    if not snippets:
        return ""
    numbered = "\n\n".join(
        f"[片段 {index}]\n{snippet}" for index, snippet in enumerate(snippets, start=1)
    )
    return f"{RAG_PREFIX}{numbered}"


def send_chat_message(
    db: Session,
    project: FitnessProject,
    user_message: str,
) -> tuple[str, list[dict]]:
    """严格按接口文档顺序执行：读 prompt → 读历史 → RAG → 组装 → 调模型 → 双写记录。"""

    # ① 读取当前项目的 system_prompt
    system_prompt = project.system_prompt

    # ② 读取该项目历史对话（后续按 token 预算裁剪）
    history = (
        db.query(ChatHistory)
        .filter(ChatHistory.project_id == project.id)
        .order_by(ChatHistory.id.asc())
        .all()
    )

    # ③ RAG 检索公共健身知识库
    try:
        references = retrieve_with_evidence(user_message)
    except RAGError as exc:
        logger.error("RAG 检索失败：%s", exc)
        raise AppError(500, "RAG 检索失败，请检查后端向量库与 Embedding 配置") from exc
    snippets = [item["snippet"] for item in references]

    # ④ 组装 system_prompt + 裁剪后的历史对话 + RAG 片段 + 新消息
    history_messages, omitted = build_history_messages(history)
    if omitted:
        logger.info("上下文裁剪：省略 %s 条历史消息", omitted)
    messages: list[dict[str, str]] = _messages_prefix(system_prompt, omitted)
    messages.extend(history_messages)

    rag_block = _build_rag_block(snippets)
    final_user_content = (
        f"{rag_block}{RAG_SUFFIX}{user_message}" if rag_block else user_message
    )
    messages.append({"role": "user", "content": final_user_content})

    try:
        ai_content = chat_completion(messages, scene="chat", project_id=project.id)
    except LLMError as exc:
        logger.error("大模型调用失败：%s", exc)
        raise AppError(500, "大模型调用失败，请检查后端 .env 中的 LLM 配置") from exc

    ai_content = ensure_disclaimer(ai_content)

    # 大模型成功后，用户消息与 AI 回复一起落库。
    db.add(ChatHistory(project_id=project.id, role="user", content=user_message))
    db.add(
        ChatHistory(
            project_id=project.id,
            role="assistant",
            content=ai_content,
            references_json=json.dumps(references, ensure_ascii=False),
        )
    )
    db.commit()

    return ai_content, references


def ensure_llm_configured() -> None:
    """流式路径在开始响应前检查 LLM 配置，配置缺失时仍返回普通 JSON 500。"""
    if not settings.llm_configured:
        raise AppError(500, "大模型调用失败，请检查后端 .env 中的 LLM 配置")


def prepare_stream_messages(
    db: Session,
    project: FitnessProject,
    user_message: str,
) -> tuple[list[dict[str, str]], list[dict]]:
    """在关闭请求级 Session 前完成上下文组装，只返回纯数据。"""

    system_prompt = project.system_prompt

    history = (
        db.query(ChatHistory)
        .filter(ChatHistory.project_id == project.id)
        .order_by(ChatHistory.id.asc())
        .all()
    )

    try:
        references = retrieve_with_evidence(user_message)
    except RAGError as exc:
        logger.error("RAG 检索失败：%s", exc)
        raise AppError(500, "RAG 检索失败，请检查后端向量库与 Embedding 配置") from exc
    snippets = [item["snippet"] for item in references]

    history_messages, omitted = build_history_messages(history)
    if omitted:
        logger.info("上下文裁剪：省略 %s 条历史消息", omitted)
    messages: list[dict[str, str]] = _messages_prefix(system_prompt, omitted)
    messages.extend(history_messages)

    rag_block = _build_rag_block(snippets)
    final_user_content = (
        f"{rag_block}{RAG_SUFFIX}{user_message}" if rag_block else user_message
    )
    messages.append({"role": "user", "content": final_user_content})
    return messages, references


def persist_stream_exchange(
    project_id: int,
    user_message: str,
    ai_content: str,
    references: list[dict],
) -> None:
    """流式成功后，用独立短 Session 在同一事务写入 user 和 assistant。"""

    db = SessionLocal()
    try:
        db.add(ChatHistory(project_id=project_id, role="user", content=user_message))
        db.add(
            ChatHistory(
                project_id=project_id,
                role="assistant",
                content=ai_content,
                references_json=json.dumps(references, ensure_ascii=False),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        try:
            db.close()
        except Exception:  # noqa: BLE001
            logger.exception("关闭流式落库 Session 失败")


def _sse_frame(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def stream_chat_events(
    messages: list[dict[str, str]],
    project_id: int,
    user_message: str,
    references: list[dict],
):
    """流式生成 SSE 帧；成功提交数据库后才发送 done。"""

    started = time.perf_counter()
    parts: list[str] = []
    upstream = stream_chat(messages)

    try:
        async for delta in upstream:
            parts.append(delta)
            yield _sse_frame({"type": "delta", "content": delta})
    except asyncio.CancelledError:
        raise
    except LLMStreamError as exc:
        logger.error("大模型流式生成失败：%s", exc)
        yield _sse_frame(
            {"type": "error", "code": 500, "msg": "大模型生成失败，请稍后重试"}
        )
        return
    except Exception as exc:  # noqa: BLE001
        logger.exception("流式生成异常：%s", exc)
        yield _sse_frame(
            {"type": "error", "code": 500, "msg": "生成回复失败，请稍后重试"}
        )
        return
    finally:
        await upstream.aclose()

    ai_content = ensure_disclaimer("".join(parts))

    # 流式接口不返回 usage（没有开 stream_options），这里按字符估算并标记 estimated。
    usage = {
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "prompt_tokens": sum(estimate_tokens(item.get("content", "")) for item in messages),
        "completion_tokens": estimate_tokens(ai_content),
        "estimated": True,
    }
    usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
    record_llm_call(
        scene="chat",
        model=settings.llm_model,
        prompt_tokens=usage["prompt_tokens"],
        completion_tokens=usage["completion_tokens"],
        duration_ms=usage["duration_ms"],
        success=True,
        estimated=True,
        project_id=project_id,
    )

    try:
        await run_in_threadpool(
            persist_stream_exchange,
            project_id,
            user_message,
            ai_content,
            references,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("流式回复落库失败：%s", exc)
        yield _sse_frame(
            {"type": "error", "code": 500, "msg": "回复保存失败，请稍后重试"}
        )
        return

    yield _sse_frame(
        {
            "type": "done",
            "ai_content": ai_content,
            "references": references,
            "usage": usage,
        }
    )
