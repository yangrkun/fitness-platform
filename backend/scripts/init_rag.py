"""初始化 / 重建公共健身知识库。

用法（在 backend 目录下）：
    python -m scripts.init_rag
    python -m scripts.init_rag --reset
"""

import argparse
import logging
import sys

from app.services.rag import seed_knowledge

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化 RAG 健身知识库")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="删除现有集合后重新写入（更换 Embedding 模型后必须执行）",
    )
    args = parser.parse_args()

    try:
        total = seed_knowledge(force=args.reset)
    except Exception as exc:  # noqa: BLE001
        print(f"知识库初始化失败：{exc}", file=sys.stderr)
        raise SystemExit(1)

    print(f"知识库初始化完成，当前片段数：{total}")


if __name__ == "__main__":
    main()
