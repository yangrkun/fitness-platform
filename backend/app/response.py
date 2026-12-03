from typing import Any


def ok(data: Any = None, msg: str = "操作成功") -> dict[str, Any]:
    return {"code": 200, "msg": msg, "data": data}
