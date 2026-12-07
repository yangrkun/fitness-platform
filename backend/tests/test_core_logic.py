"""核心纯逻辑单测：不依赖数据库、不依赖外部模型。

覆盖三块最容易出错、也最值得回归的逻辑：
1. token 估算与上下文预算裁剪
2. 免责声明的去重与补齐
3. 重排结果解析与计划 JSON 清洗
"""

from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.services.chat_service import (
    build_history_messages,
    ensure_disclaimer,
    estimate_tokens,
    strip_disclaimer_blocks,
)
from app.services.plan_service import strip_json_fence
from app.services.rag import _parse_rank_order


def _history(count: int, length: int = 200) -> list[SimpleNamespace]:
    """造一段交替的 user/assistant 历史。"""

    rows = []
    for index in range(count):
        role = "user" if index % 2 == 0 else "assistant"
        rows.append(SimpleNamespace(role=role, content=f"第{index}条" + "练" * length))
    return rows


# --------------------------------------------------------------------------
# token 估算
# --------------------------------------------------------------------------


def test_estimate_tokens_counts_chinese_by_char():
    assert estimate_tokens("你好") == 3


def test_estimate_tokens_counts_ascii_by_four_chars():
    assert estimate_tokens("abcdefgh") == 3


def test_estimate_tokens_empty_string_is_positive():
    # 即使空串也返回 1，避免"零成本"消息无限堆积
    assert estimate_tokens("") == 1


def test_estimate_tokens_none_is_safe():
    assert estimate_tokens(None) == 1


# --------------------------------------------------------------------------
# 上下文预算
# --------------------------------------------------------------------------


def test_build_history_returns_all_when_under_budget():
    rows = _history(4, length=5)
    messages, omitted = build_history_messages(rows, budget=100000, keep_recent=10)

    assert len(messages) == 4
    assert omitted == 0


def test_build_history_keeps_recent_messages_under_tight_budget():
    rows = _history(40)
    messages, omitted = build_history_messages(rows, budget=3000, keep_recent=10)

    assert len(messages) >= 10, "最近 N 条必须无条件保留"
    assert omitted == 40 - len(messages)
    assert messages[-1]["content"] == rows[-1].content


def test_build_history_never_splits_message_content():
    rows = _history(20)
    messages, _ = build_history_messages(rows, budget=800, keep_recent=2)
    contents = [item["content"] for item in messages]

    for content in contents:
        assert content in [row.content for row in rows]


def test_build_history_strips_disclaimer_from_assistant_rows():
    rows = [
        SimpleNamespace(role="assistant", content="练腿没问题。\n\n> ⚠️ 本方案仅作参考，不能替代医生。"),
    ]
    messages, _ = build_history_messages(rows, budget=100000, keep_recent=10)

    assert "不能替代医生" not in messages[0]["content"]


def test_build_history_skips_empty_and_system_rows():
    rows = [
        SimpleNamespace(role="system", content="system prompt"),
        SimpleNamespace(role="user", content=""),
        SimpleNamespace(role="user", content="深蹲怎么练"),
    ]
    messages, omitted = build_history_messages(rows, budget=100000, keep_recent=10)

    assert len(messages) == 1
    assert omitted == 0


def test_context_settings_have_defaults():
    settings = get_settings()
    assert settings.context_max_tokens > 0
    assert settings.context_keep_recent > 0


# --------------------------------------------------------------------------
# 免责声明
# --------------------------------------------------------------------------


DISCLAIMER = "> ⚠️ 本方案仅作参考，不能替代医生或专业营养师。"


def test_strip_disclaimer_removes_block():
    content = f"每周练 4 天。\n\n{DISCLAIMER}"
    cleaned = strip_disclaimer_blocks(content)

    assert "每周练 4 天。" in cleaned
    assert "不能替代医生" not in cleaned


def test_strip_disclaimer_keeps_original_when_nothing_to_strip():
    content = "每周练 4 天，注意渐进超负荷。"
    assert strip_disclaimer_blocks(content) == content


def test_strip_disclaimer_keeps_original_when_result_would_be_empty():
    assert strip_disclaimer_blocks(DISCLAIMER) == DISCLAIMER


def test_ensure_disclaimer_appends_when_missing():
    result = ensure_disclaimer("每周练 4 天。")
    assert result.count("⚠️") == 1
    assert result.startswith("每周练 4 天。")


def test_ensure_disclaimer_keeps_single_existing_block():
    content = f"每周练 4 天。\n\n{DISCLAIMER}"
    assert ensure_disclaimer(content) == content


def test_ensure_disclaimer_dedupes_multiple_blocks():
    content = f"{DISCLAIMER}\n\n每周练 4 天。\n\n{DISCLAIMER}"
    result = ensure_disclaimer(content)

    assert result.count("⚠️") == 1
    assert "每周练 4 天。" in result


def test_ensure_disclaimer_fills_empty_reply():
    assert "⚠️" in ensure_disclaimer("")


# --------------------------------------------------------------------------
# 重排序号解析
# --------------------------------------------------------------------------


def test_parse_rank_order_basic():
    assert _parse_rank_order("排序结果：[2, 0, 1]", 3) == [2, 0, 1]


def test_parse_rank_order_returns_none_without_json():
    assert _parse_rank_order("我觉得第 2 条最相关", 3) is None


def test_parse_rank_order_returns_none_on_bad_json():
    assert _parse_rank_order("[1, 2,", 3) is None


def test_parse_rank_order_drops_out_of_range_and_duplicates():
    assert _parse_rank_order("[0, 0, 9]", 3) == [0, 1, 2]


def test_parse_rank_order_backfills_missing_candidates():
    # 模型只给了两条，剩下的必须按原顺序补齐，避免丢片段
    assert _parse_rank_order("[2, 0]", 4) == [2, 0, 1, 3]


def test_parse_rank_order_all_invalid_returns_none():
    assert _parse_rank_order("[9, 8]", 3) is None


# --------------------------------------------------------------------------
# 计划 JSON 清洗
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected",
    [
        ('```json\n{"days": []}\n```', '{"days": []}'),
        ('```\n{"days": []}\n```', '{"days": []}'),
        ('{"days": []}', '{"days": []}'),
    ],
)
def test_strip_json_fence(raw, expected):
    assert strip_json_fence(raw) == expected