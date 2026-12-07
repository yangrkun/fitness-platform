import re
from datetime import datetime

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def fmt_dt(value: datetime | None) -> str | None:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else None


def fmt_num(value: float | int | None) -> str:
    """175.0 -> 175，保留正常的体重小数。"""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def estimate_tokens(text: str) -> int:
    """粗略估算 token 数：中文按 1 字 1 token，其余按 4 字符 1 token。

    上下文预算、成本统计在拿不到厂商 usage 时都用它兜底。
    """

    content = text or ""
    chinese = len(_CJK_RE.findall(content))
    others = len(content) - chinese
    return chinese + others // 4 + 1
