"""RAG 封装：公共健身知识库的向量化、入库与检索。

向量库只保存公共健身知识，不写入任何用户业务数据。
Embedding 服务地址、密钥、模型全部来自后端 .env。
"""

import hashlib
import json
import logging
import re
import threading
from pathlib import Path

import chromadb
import httpx
from chromadb.config import Settings as ChromaSettings

from ..config import settings
from ..errors import LLMError, RAGError
from .llm_client import chat_completion

logger = logging.getLogger(__name__)

_lock = threading.RLock()
_client = None
_collection = None

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
BATCH_SIZE = 10  # 阿里百炼 text-embedding-v3 单次请求最多 10 条文本
CHUNK_SIZE = 480

RERANK_PROMPT = """你是健身知识库的检索重排器。请判断下面每个候选片段与用户问题的相关性，
按相关性从高到低排序。

用户问题：{query}

候选片段：
{candidates}

只输出一个 JSON 数组：元素是候选编号，按相关性从高到低排列，
必须包含全部编号，不要输出解释、文字或代码块标记。例如：[2,0,1]"""


def _get_client():
    global _client
    if _client is None:
        persist_dir = Path(settings.chroma_persist_dir).expanduser()
        persist_dir.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(
            path=str(persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _client


def get_collection():
    global _collection
    if _collection is None:
        with _lock:
            if _collection is None:
                _collection = _get_client().get_or_create_collection(
                    name=settings.chroma_collection
                )
    return _collection


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    if not settings.embedding_configured or (
        not settings.embedding_base_url and not settings.embedding_key
    ):
        raise RAGError(
            "未配置 Embedding 服务，请在后端 .env 中设置 EMBEDDING_BASE_URL / EMBEDDING_API_KEY"
        )

    url = f"{settings.embedding_base}/embeddings"
    payload = {"model": settings.embedding_model, "input": texts}
    headers = {"Content-Type": "application/json"}
    if settings.embedding_key:
        headers["Authorization"] = f"Bearer {settings.embedding_key}"

    try:
        with httpx.Client(timeout=settings.embedding_timeout) as client:
            response = client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        logger.exception("Embedding 网络请求失败")
        raise RAGError(f"Embedding 请求失败：{exc}") from exc

    if response.status_code >= 400:
        logger.error("Embedding HTTP %s: %s", response.status_code, response.text[:500])
        raise RAGError(f"Embedding 接口返回 HTTP {response.status_code}")

    try:
        body = response.json()
        items = sorted(body["data"], key=lambda item: item.get("index", 0))
        vectors = [item["embedding"] for item in items]
    except (ValueError, KeyError, TypeError) as exc:
        logger.error("Embedding 响应解析失败：%s", response.text[:500])
        raise RAGError("Embedding 返回格式异常") from exc

    if len(vectors) != len(texts):
        raise RAGError("Embedding 返回数量与请求不一致")
    return vectors


def retrieve(query: str, top_k: int | None = None) -> list[str]:
    """检索与用户问题最相关的知识库片段。"""

    query = (query or "").strip()
    if not query:
        return []

    try:
        collection = get_collection()
        total = collection.count()
        if total == 0:
            logger.warning("知识库为空，请先执行：python -m scripts.init_rag")
            return []

        n_results = max(1, min(top_k or settings.rag_top_k, total))
        query_vector = embed_texts([query])[0]
        result = collection.query(
            query_embeddings=[query_vector],
            n_results=n_results,
            include=["documents"],
        )
        documents = (result.get("documents") or [[]])[0]
        return [doc for doc in documents if doc]
    except RAGError:
        raise
    except Exception as exc:
        logger.exception("RAG 检索失败")
        raise RAGError(str(exc)) from exc


def _parse_rank_order(text: str, total: int) -> list[int] | None:
    """从模型输出中解析编号顺序；无法解析时返回 None，由调用方回退。"""

    match = re.search(r"\[[^\]]*\]", text or "")
    if not match:
        return None
    try:
        raw_order = json.loads(match.group(0))
    except ValueError:
        return None
    if not isinstance(raw_order, list):
        return None

    seen: set[int] = set()
    order: list[int] = []
    for raw in raw_order:
        try:
            index = int(raw)
        except (TypeError, ValueError):
            continue
        if 0 <= index < total and index not in seen:
            seen.add(index)
            order.append(index)

    if not order:
        return None
    # 模型漏掉的候选按原有顺序补齐，保证不丢片段。
    order.extend(index for index in range(total) if index not in seen)
    return order


def _build_rerank_prompt(query: str, evidence: list[dict]) -> str:
    limit = max(0, settings.rag_rerank_max_chars)
    lines: list[str] = []
    for index, item in enumerate(evidence):
        snippet = (item.get("snippet") or "").replace("\n", " ").strip()
        if limit and len(snippet) > limit:
            snippet = snippet[:limit] + "…"
        lines.append(f"[{index}] {snippet}")
    return RERANK_PROMPT.format(query=query, candidates="\n".join(lines))


def _rerank_evidence(query: str, evidence: list[dict], top_k: int) -> list[dict]:
    """用 LLM 对向量召回的候选做相关性重排，任何异常都回退到向量顺序。"""

    if len(evidence) <= top_k:
        return evidence[:top_k]

    messages = [{"role": "user", "content": _build_rerank_prompt(query, evidence)}]
    # 第一次带思维链，排序质量更高；失败时第二次关闭推理，更快更稳。
    attempts = (
        {"max_tokens": 3000},
        {"max_tokens": 800, "extra_body": {"reasoning_effort": "none"}},
    )

    last_error = ""
    for number, options in enumerate(attempts, start=1):
        try:
            answer = chat_completion(messages, temperature=0, scene="rerank", **options)
        except LLMError as exc:
            last_error = str(exc)
            logger.warning("重排第 %s 次调用失败：%s", number, exc)
            continue

        order = _parse_rank_order(answer, len(evidence))
        if order is not None:
            return [evidence[index] for index in order[:top_k]]

        last_error = f"结果无法解析：{(answer or '')[:120]}"
        logger.warning("重排第 %s 次结果无法解析", number)

    logger.warning("重排未成功，回退向量顺序：%s", last_error)
    return evidence[:top_k]


def retrieve_with_evidence(
    query: str,
    top_k: int | None = None,
    *,
    recall_k: int | None = None,
    rerank: bool | None = None,
) -> list[dict]:
    """两阶段检索：向量召回候选，再用 LLM 重排，返回 source / snippet / score 证据。

    score 始终是向量相似度（1/(1+distance)），重排只改变顺序，不改变证据口径。
    """

    query = (query or "").strip()
    if not query:
        return []

    final_k = max(1, top_k or settings.rag_top_k)
    use_rerank = settings.rag_rerank_enabled if rerank is None else rerank
    recall = final_k
    if use_rerank:
        recall = max(final_k, recall_k or settings.rag_recall_k)

    try:
        collection = get_collection()
        total = collection.count()
        if total == 0:
            logger.warning("知识库为空，请先执行：python -m scripts.init_rag")
            return []

        n_results = max(1, min(recall, total))
        query_vector = embed_texts([query])[0]
        result = collection.query(
            query_embeddings=[query_vector],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        evidence: list[dict] = []
        for index, document in enumerate(documents):
            if not document:
                continue
            metadata = metadatas[index] if index < len(metadatas) else None
            source = "unknown"
            if isinstance(metadata, dict) and metadata.get("source"):
                source = str(metadata["source"])
            distance = distances[index] if index < len(distances) else None
            try:
                score = round(1 / (1 + float(distance)), 4)
            except (TypeError, ValueError):
                score = 0.0
            evidence.append(
                {
                    "source": source,
                    "snippet": document,
                    "score": score,
                }
            )

        if use_rerank:
            return _rerank_evidence(query, evidence, final_k)
        return evidence[:final_k]
    except RAGError:
        raise
    except Exception as exc:
        logger.exception("RAG 证据检索失败")
        raise RAGError(str(exc)) from exc


def _split_markdown(text: str, max_chars: int = CHUNK_SIZE) -> list[str]:
    sections: list[tuple[str, str]] = []
    heading = ""
    buffer: list[str] = []

    for line in text.splitlines():
        if re.match(r"^#{1,3}\s+", line):
            body = "\n".join(buffer).strip()
            if heading or body:
                sections.append((heading, body))
            heading = line.strip()
            buffer = []
        else:
            buffer.append(line)

    body = "\n".join(buffer).strip()
    if heading or body:
        sections.append((heading, body))

    chunks: list[str] = []
    for section_heading, section_body in sections:
        if not section_body:
            if section_heading:
                chunks.append(section_heading)
            continue

        prefix = f"{section_heading}\n\n" if section_heading else ""
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", section_body) if p.strip()]
        current = ""

        for paragraph in paragraphs:
            if len(paragraph) > max_chars:
                if current:
                    chunks.append(prefix + current)
                    current = ""
                for offset in range(0, len(paragraph), max_chars):
                    chunks.append(prefix + paragraph[offset : offset + max_chars])
                continue

            candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
            if current and len(prefix) + len(candidate) > max_chars:
                chunks.append(prefix + current)
                current = paragraph
            else:
                current = candidate

        if current:
            chunks.append(prefix + current)

    return [chunk.strip() for chunk in chunks if chunk.strip()]


def _load_knowledge_items() -> list[dict[str, str]]:
    if not KNOWLEDGE_DIR.exists():
        raise RAGError(f"知识库目录不存在：{KNOWLEDGE_DIR}")

    items: list[dict[str, str]] = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for index, chunk in enumerate(_split_markdown(text)):
            digest = hashlib.sha1(
                f"{path.stem}:{index}:{chunk}".encode("utf-8")
            ).hexdigest()[:16]
            items.append(
                {
                    "id": f"{path.stem}-{digest}",
                    "document": chunk,
                    "source": path.stem,
                }
            )
    return items


def _reset_collection() -> None:
    global _collection
    with _lock:
        client = _get_client()
        try:
            client.delete_collection(settings.chroma_collection)
        except Exception:  # 集合不存在时忽略
            pass
        _collection = None


def seed_knowledge(force: bool = False) -> int:
    """将示例知识库写入 Chroma；返回当前片段总数。"""

    collection = get_collection()
    if force:
        _reset_collection()
        collection = get_collection()

    existing = collection.count()
    if existing > 0:
        return existing

    items = _load_knowledge_items()
    if not items:
        raise RAGError("知识库目录中没有可用的 Markdown 文档")

    for start in range(0, len(items), BATCH_SIZE):
        batch = items[start : start + BATCH_SIZE]
        documents = [item["document"] for item in batch]
        vectors = embed_texts(documents)
        collection.add(
            ids=[item["id"] for item in batch],
            documents=documents,
            embeddings=vectors,
            metadatas=[{"source": item["source"]} for item in batch],
        )

    total = collection.count()
    logger.info("健身知识库初始化完成，共 %s 个片段", total)
    return total
