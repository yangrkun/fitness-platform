import json
import logging
import time
from collections.abc import AsyncIterator

import httpx

from .. import metrics
from ..config import settings
from ..errors import LLMError, LLMStreamError
from ..utils import estimate_tokens

logger = logging.getLogger(__name__)


def _endpoint(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def _prompt_tokens(messages: list[dict[str, str]]) -> int:
    return sum(estimate_tokens(str(item.get("content", ""))) for item in messages)


def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout: float | None = None,
    extra_body: dict | None = None,
    scene: str = "chat",
    project_id: int | None = None,
) -> str:
    """调用 OpenAI 兼容的 Chat Completions 接口。

    API Key、Base URL、模型名全部来自后端 .env，源码中不包含任何密钥。
    extra_body 用于透传厂商扩展参数（例如关闭推理的 reasoning_effort）。
    scene 只用于成本统计打点（chat / welcome / plan / rerank）。
    """

    started = time.perf_counter()
    usage: dict | None = None
    content = ""

    def _record(success: bool) -> None:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        prompt_tokens = (usage or {}).get("prompt_tokens")
        completion_tokens = (usage or {}).get("completion_tokens")
        estimated = prompt_tokens is None or completion_tokens is None
        metrics.record_llm_call(
            scene=scene,
            model=settings.llm_model,
            prompt_tokens=prompt_tokens if prompt_tokens is not None else _prompt_tokens(messages),
            completion_tokens=completion_tokens if completion_tokens is not None else estimate_tokens(content),
            duration_ms=elapsed_ms,
            success=success,
            estimated=estimated,
            project_id=project_id,
        )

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

    if extra_body:
        for key, value in extra_body.items():
            payload.setdefault(key, value)

    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    url = _endpoint(settings.llm_base_url, "chat/completions")

    request_timeout = settings.llm_timeout if timeout is None else timeout
    try:
        with httpx.Client(timeout=request_timeout) as client:
            response = client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        logger.exception("LLM 网络请求失败")
        _record(False)
        raise LLMError(f"网络请求失败：{exc}") from exc

    if response.status_code >= 400:
        logger.error("LLM HTTP %s: %s", response.status_code, response.text[:500])
        _record(False)
        raise LLMError(f"大模型接口返回 HTTP {response.status_code}")

    try:
        body = response.json()
        content = body["choices"][0]["message"]["content"]
        raw_usage = body.get("usage")
        usage = raw_usage if isinstance(raw_usage, dict) else None
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.error("LLM 响应解析失败：%s", response.text[:500])
        _record(False)
        raise LLMError("大模型返回格式异常") from exc

    # 兼容少数返回 content 数组的 OpenAI 兼容服务。
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )

    content = (content or "").strip()
    if not content:
        _record(False)
        raise LLMError("大模型返回了空内容")

    _record(True)
    return content


async def stream_chat(
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> AsyncIterator[str]:
    """调用 OpenAI 兼容的流式 Chat Completions 接口，只产出正文增量。"""

    if not settings.llm_configured:
        raise LLMStreamError(
            "未配置大模型服务，请在后端 .env 中填写 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL"
        )

    payload: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": True,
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
        "Accept": "text/event-stream",
    }
    url = _endpoint(settings.llm_base_url, "chat/completions")
    emitted = False

    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code >= 400:
                    body = await response.aread()
                    logger.error(
                        "LLM stream HTTP %s: %s",
                        response.status_code,
                        body[:500],
                    )
                    raise LLMStreamError(f"大模型接口返回 HTTP {response.status_code}")

                content_type = response.headers.get("content-type", "").lower()
                if "text/event-stream" not in content_type:
                    body = await response.aread()
                    logger.error(
                        "LLM stream content-type %s: %s",
                        content_type,
                        body[:500],
                    )
                    raise LLMStreamError("大模型没有返回 text/event-stream 流")

                async for raw_line in response.aiter_lines():
                    line = raw_line.strip()
                    if not line or not line.startswith("data:"):
                        continue

                    data = line[5:].strip()
                    if not data:
                        continue
                    if data == "[DONE]":
                        break

                    try:
                        event = json.loads(data)
                    except ValueError as exc:
                        raise LLMStreamError("大模型流式帧解析失败") from exc

                    if not isinstance(event, dict):
                        raise LLMStreamError("大模型流式帧格式异常")

                    choices = event.get("choices")
                    if choices is None:
                        continue
                    if not isinstance(choices, list):
                        raise LLMStreamError("大模型流式帧 choices 格式异常")
                    if not choices:
                        continue

                    choice = choices[0]
                    if not isinstance(choice, dict):
                        raise LLMStreamError("大模型流式帧 choice 格式异常")

                    delta = choice.get("delta")
                    if not isinstance(delta, dict):
                        continue

                    content = delta.get("content")
                    if isinstance(content, str) and content:
                        emitted = True
                        yield content
    except LLMStreamError:
        raise
    except httpx.HTTPError as exc:
        logger.exception("LLM 流式网络请求失败")
        raise LLMStreamError(f"大模型流式请求失败：{exc}") from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("LLM 流式调用失败")
        raise LLMStreamError(f"大模型流式调用失败：{exc}") from exc

    if not emitted:
        raise LLMStreamError("大模型返回了空内容")
