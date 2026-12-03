import logging

import httpx

from ..config import settings
from ..errors import LLMError

logger = logging.getLogger(__name__)


def _endpoint(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """调用 OpenAI 兼容的 Chat Completions 接口。

    API Key、Base URL、模型名全部来自后端 .env，源码中不包含任何密钥。
    """

    if not settings.llm_configured:
        raise LLMError(
            "未配置大模型服务，请在后端 .env 中填写 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL"
        )

    payload: dict = {
        "model": settings.llm_model,
        "messages": messages,
    }
    temp = settings.llm_temperature if temperature is None else temperature
    if temp is not None:
        payload["temperature"] = temp

    limit = settings.llm_max_tokens if max_tokens is None else max_tokens
    if limit and limit > 0:
        payload["max_tokens"] = limit

    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    url = _endpoint(settings.llm_base_url, "chat/completions")

    try:
        with httpx.Client(timeout=settings.llm_timeout) as client:
            response = client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        logger.exception("LLM 网络请求失败")
        raise LLMError(f"网络请求失败：{exc}") from exc

    if response.status_code >= 400:
        logger.error("LLM HTTP %s: %s", response.status_code, response.text[:500])
        raise LLMError(f"大模型接口返回 HTTP {response.status_code}")

    try:
        body = response.json()
        content = body["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.error("LLM 响应解析失败：%s", response.text[:500])
        raise LLMError("大模型返回格式异常") from exc

    # 兼容少数返回 content 数组的 OpenAI 兼容服务。
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )

    content = (content or "").strip()
    if not content:
        raise LLMError("大模型返回了空内容")
    return content
