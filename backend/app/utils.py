from datetime import datetime


def fmt_dt(value: datetime | None) -> str | None:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else None


def fmt_num(value: float | int | None) -> str:
    """175.0 -> 175，保留正常的体重小数。"""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)
