import logging

from sqlalchemy.orm import Session

from ..config import settings
from ..errors import AppError, LLMError, RAGError
from ..models import ChatHistory, FitnessProject
from .llm_client import chat_completion
from .rag import retrieve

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


def ensure_disclaimer(content: str) -> str:
    text = (content or "").strip()
    # 必须包含完整的标准免责提示，不能只出现半句。
    if settings.disclaimer not in text:
        text = f"{text}\n\n> ⚠️ {settings.disclaimer}"
    return text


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
        content = chat_completion(messages, temperature=0.7)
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
) -> str:
    """严格按接口文档顺序执行：读 prompt → 读历史 → RAG → 组装 → 调模型 → 双写记录。"""

    # ① 读取当前项目的 system_prompt
    system_prompt = project.system_prompt

    # ② 读取该项目全部历史对话
    history = (
        db.query(ChatHistory)
        .filter(ChatHistory.project_id == project.id)
        .order_by(ChatHistory.id.asc())
        .all()
    )

    # ③ RAG 检索公共健身知识库
    try:
        snippets = retrieve(user_message)
    except RAGError as exc:
        logger.error("RAG 检索失败：%s", exc)
        raise AppError(500, "RAG 检索失败，请检查后端向量库与 Embedding 配置") from exc

    # ④ 组装 system_prompt + 历史对话 + RAG 片段 + 新消息
    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt}
    ]
    messages.extend(
        {"role": item.role, "content": item.content}
        for item in history
        if item.role in ("user", "assistant")
    )

    rag_block = _build_rag_block(snippets)
    final_user_content = (
        f"{rag_block}{RAG_SUFFIX}{user_message}" if rag_block else user_message
    )
    messages.append({"role": "user", "content": final_user_content})

    try:
        ai_content = chat_completion(messages)
    except LLMError as exc:
        logger.error("大模型调用失败：%s", exc)
        raise AppError(500, "大模型调用失败，请检查后端 .env 中的 LLM 配置") from exc

    ai_content = ensure_disclaimer(ai_content)

    # 大模型成功后，用户消息与 AI 回复一起落库。
    db.add(ChatHistory(project_id=project.id, role="user", content=user_message))
    db.add(ChatHistory(project_id=project.id, role="assistant", content=ai_content))
    db.commit()

    return ai_content
