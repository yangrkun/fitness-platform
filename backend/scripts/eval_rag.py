"""RAG 检索评测：不依赖 LLM，直接评估 Chroma 召回。

用法：
    python -m scripts.eval_rag
    python -m scripts.eval_rag --top-k 3
"""

import argparse
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.services.rag import retrieve_with_evidence

CASES = [
    {
        "query": "训练重量和次数应该怎么慢慢加？动作标准是不是比重量更重要？",
        "expect_any": ["渐进超负荷", "动作质量"],
        "topic": "训练总原则",
    },
    {
        "query": "两次练同一个肌群中间要隔多久才够恢复？",
        "expect_any": ["48 小时", "恢复时间"],
        "topic": "训练总原则",
    },
    {
        "query": "刚开始健身，一周练几次、每次练哪些动作比较合适？",
        "expect_any": ["每周训练 3 天", "深蹲或腿举", "划船"],
        "topic": "新手一周全身训练模板",
    },
    {
        "query": "新手每次训练前后应该怎么安排热身、核心和拉伸？",
        "expect_any": ["动态热身 8 分钟", "放松拉伸 8 分钟"],
        "topic": "新手一周全身训练模板",
    },
    {
        "query": "想长肌肉，每个肌群每周安排多少组比较合适？",
        "expect_any": ["10-20 个有效组"],
        "topic": "增肌训练指南",
    },
    {
        "query": "增肌期每天蛋白质和热量大概要吃多少？",
        "expect_any": ["1.6-2.2 克", "200-300 千卡"],
        "topic": "增肌训练指南",
    },
    {
        "query": "减脂时每天制造多大热量缺口比较稳妥？",
        "expect_any": ["300-500 千卡"],
        "topic": "减脂训练与饮食",
    },
    {
        "query": "减脂期蛋白质和主食应该优先选哪些食物？",
        "expect_any": ["鸡胸", "全谷物"],
        "topic": "减脂训练与饮食",
    },
    {
        "query": "深蹲时膝盖和脚尖的朝向怎么对齐，背要注意什么？",
        "expect_any": ["膝盖与脚尖方向一致", "背部中立"],
        "topic": "常见动作标准与替代",
    },
    {
        "query": "硬拉时腰不舒服，可以换成哪些替代动作？",
        "expect_any": ["臀桥", "罗马尼亚硬拉"],
        "topic": "常见动作标准与替代",
    },
    {
        "query": "每周有氧运动多少分钟比较合适？",
        "expect_any": ["150 分钟", "75 分钟"],
        "topic": "有氧与心肺训练",
    },
    {
        "query": "HIIT 一周安排几次比较安全，适合什么人？",
        "expect_any": ["HIIT", "1-2 次"],
        "topic": "有氧与心肺训练",
    },
    {
        "query": "一餐饭怎么用手掌和拳头估算蛋白质、主食和蔬菜？",
        "expect_any": ["一掌蛋白质", "一拳主食", "两拳蔬菜"],
        "topic": "饮食方案原则",
    },
    {
        "query": "乳糖不耐受或坚果过敏时，饮食方案怎么替换？",
        "expect_any": ["无乳糖奶", "坚果过敏"],
        "topic": "饮食方案原则",
    },
    {
        "query": "膝盖不舒服时，除了降低深蹲幅度，还应该重点加强哪些肌肉？",
        "expect_any": ["臀中肌", "股四头肌"],
        "topic": "伤病情况与训练禁忌",
    },
    {
        "query": "高血压人群训练时呼吸方式要注意什么？",
        "expect_any": ["憋气发力", "规律呼吸"],
        "topic": "伤病情况与训练禁忌",
    },
    {
        "query": "睡眠为什么对训练恢复这么重要，每天睡多久？",
        "expect_any": ["7-9 小时", "恢复的核心"],
        "topic": "恢复与睡眠",
    },
    {
        "query": "训练多久应该安排一次减量周，训练量降多少？",
        "expect_any": ["4-6 周", "30-40%"],
        "topic": "恢复与睡眠",
    },
    {
        "query": "训练中出现哪些身体信号必须马上停下来？",
        "expect_any": ["胸闷胸痛", "异常心悸"],
        "topic": "安全红线与免责声明",
    },
    {
        "query": "AI 给的训练和饮食方案能代替医生或营养师吗？",
        "expect_any": ["不能替代医生", "注册营养师"],
        "topic": "安全红线与免责声明",
    },
]


def evaluate(top_k: int) -> dict:
    results = []
    for index, case in enumerate(CASES, start=1):
        evidence = retrieve_with_evidence(case["query"], top_k=top_k)
        hit = None
        for item in evidence:
            snippet = item.get("snippet", "")
            if all(keyword in snippet for keyword in case["expect_any"]):
                hit = item
                break
        results.append(
            {
                "index": index,
                "topic": case["topic"],
                "query": case["query"],
                "expect_any": case["expect_any"],
                "hit": hit is not None,
                "source": hit["source"] if hit else "",
                "score": hit["score"] if hit else None,
                "snippet": hit["snippet"] if hit else "",
                "candidates": evidence,
            }
        )
    return {"top_k": top_k, "results": results}


def render_report(evaluation: dict, recall: float) -> str:
    results = evaluation["results"]
    top_k = evaluation["top_k"]
    lines = [
        "# RAG 检索评测报告",
        "",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 评测方式：不调用 LLM，直接调用 `retrieve_with_evidence`",
        f"- Top-K：{top_k}",
        f"- 题目数：{len(results)}",
        f"- 命中数：{sum(1 for item in results if item['hit'])}",
        f"- **Recall@{top_k}：{recall:.2f}**",
        "",
        "## 逐条结果",
        "",
        "| # | 主题 | Query | 命中 | Source | Score | 命中片段前 40 字 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in results:
        snippet = (
            item["snippet"][:40].replace("\n", " ").replace("|", "\\|")
            if item["snippet"]
            else ""
        )
        score = f"{item['score']:.4f}" if item["score"] is not None else "-"
        lines.append(
            "| {index} | {topic} | {query} | {hit} | {source} | {score} | {snippet} |".format(
                index=item["index"],
                topic=item["topic"],
                query=item["query"].replace("|", "\\|"),
                hit="是" if item["hit"] else "否",
                source=item["source"] or "-",
                score=score,
                snippet=snippet,
            )
        )

    misses = [item for item in results if not item["hit"]]
    lines.extend(["", "## 未命中原因分析", ""])
    if not misses:
        lines.append("本轮全部命中。")
    else:
        for item in misses:
            candidates = "；".join(
                f"{c['source']}({c['score']:.4f})"
                for c in item["candidates"]
            )
            lines.append(
                f"- **#{item['index']} {item['topic']}**：`{item['query']}`。"
                f"Top-{top_k} 中没有片段同时包含 {item['expect_any']}。"
                f"候选来源：{candidates or '无'}。"
                f"可能是问题改写偏离了该章节的关键词，或该章节与相邻主题在向量空间中过于接近。"
            )

    coverage: dict[str, list[int]] = defaultdict(list)
    for item in results:
        coverage[item["topic"]].append(item["index"])
    lines.extend(["", "## 主题覆盖", "", "| 二级标题 | 覆盖题目 |", "| --- | --- |"])
    for topic, indexes in coverage.items():
        lines.append(f"| {topic} | {', '.join(f'#{i}' for i in indexes)} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate RAG recall without an LLM")
    parser.add_argument("--top-k", type=int, default=4, help="top-k retrieval count")
    args = parser.parse_args()
    if args.top_k <= 0:
        raise SystemExit("--top-k must be positive")

    evaluation = evaluate(args.top_k)
    results = evaluation["results"]
    hits = sum(1 for item in results if item["hit"])
    recall = hits / len(results)
    report = render_report(evaluation, recall)

    output_path = Path(__file__).resolve().parents[1] / "data" / "eval_report.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")

    print(f"CASES={len(results)} TOP_K={args.top_k} HITS={hits} RECALL@{args.top_k}={recall:.2f}")
    print("| # | 主题 | Query | 命中 | Source | Score |")
    print("| --- | --- | --- | --- | --- | --- |")
    for item in results:
        score = f"{item['score']:.4f}" if item["score"] is not None else "-"
        print(
            f"| {item['index']} | {item['topic']} | {item['query']} | "
            f"{'是' if item['hit'] else '否'} | {item['source'] or '-'} | {score} |"
        )
    print(f"REPORT={output_path}")


if __name__ == "__main__":
    main()
