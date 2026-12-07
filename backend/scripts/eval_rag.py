"""RAG 检索评测：评估 Chroma 召回（可选叠加 LLM 重排）。

用法：
    python -m scripts.eval_rag
    python -m scripts.eval_rag --top-k 3
    python -m scripts.eval_rag --no-rerank          # 只跑向量召回
    python -m scripts.eval_rag --compare            # 向量召回 vs 向量+重排，一次出对比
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

HARD_CASES = [
    {
        "query": "最近练完第二天大腿酸得下不了楼，是不是练太猛了？",
        "expect_any": ["延迟性酸痛", "24-72 小时"],
        "topic": "恢复与睡眠",
    },
    {
        "query": "晚上总是翻来覆去睡不好，训练是不是要减一点？",
        "expect_any": ["睡眠不足", "降低训练强度"],
        "topic": "恢复与睡眠",
    },
    {
        "query": "一跑步膝盖外侧就疼，还能继续跑吗？",
        "expect_any": ["低阻力单车", "臀中肌"],
        "topic": "伤病情况与训练禁忌",
    },
    {
        "query": "肩膀一抬高手就发麻，推举还能做吗？",
        "expect_any": ["弹力带外旋", "疼痛持续超过一周"],
        "topic": "伤病情况与训练禁忌",
    },
    {
        "query": "硬拉起身的时候腰塌下去，怎么调整？",
        "expect_any": ["背部中立", "髋膝同时伸展"],
        "topic": "常见动作标准与替代",
    },
    {
        "query": "最近体重涨得有点快，是不是吃太多了？",
        "expect_any": ["0.2-0.5 公斤", "脂肪增加"],
        "topic": "增肌训练指南",
    },
]

OUT_OF_DOMAIN_CASES = [
    {
        "query": "蛋白粉买什么牌子比较好？",
        "topic": "域外-蛋白粉品牌",
        "expected_relevant": False,
    },
    {
        "query": "肌酸每天吃多少克，需要冲击期吗？",
        "topic": "域外-补剂剂量",
        "expected_relevant": False,
    },
    {
        "query": "第一次跑马拉松，提前几个月备赛比较合适？",
        "topic": "域外-马拉松备赛",
        "expected_relevant": False,
    },
    {
        "query": "家里空间小，推荐一款可调节哑铃。",
        "topic": "域外-器械购买",
        "expected_relevant": False,
    },
]


def first_hit(evidence: list[dict], keywords: list[str]) -> tuple[int | None, dict | None]:
    for rank, item in enumerate(evidence, start=1):
        snippet = item.get("snippet", "")
        if all(keyword in snippet for keyword in keywords):
            return rank, item
    return None, None


def validate_hard_queries() -> None:
    for case in HARD_CASES:
        overlap = [keyword for keyword in case["expect_any"] if keyword in case["query"]]
        if overlap:
            raise SystemExit(
                f"困难题出现字面重合：{case['query']} 与 {overlap}"
            )


def evaluate(top_k: int, rerank: bool, recall_k: int | None = None) -> dict:
    domain = []
    for index, case in enumerate(CASES, start=1):
        evidence = retrieve_with_evidence(
            case["query"], top_k=top_k, recall_k=recall_k, rerank=rerank
        )
        rank, hit = first_hit(evidence, case["expect_any"])
        domain.append(
            {
                "index": index,
                "topic": case["topic"],
                "query": case["query"],
                "expect_any": case["expect_any"],
                "rank": rank,
                "hit": hit is not None,
                "source": hit["source"] if hit else "",
                "score": hit["score"] if hit else None,
                "snippet": hit["snippet"] if hit else "",
                "top1_score": evidence[0]["score"] if evidence else None,
            }
        )

    hard = []
    for index, case in enumerate(HARD_CASES, start=1):
        evidence = retrieve_with_evidence(
            case["query"], top_k=top_k, recall_k=recall_k, rerank=rerank
        )
        rank, hit = first_hit(evidence, case["expect_any"])
        hard.append(
            {
                "index": index,
                "topic": case["topic"],
                "query": case["query"],
                "expect_any": case["expect_any"],
                "rank": rank,
                "hit": hit is not None,
                "source": hit["source"] if hit else "",
                "score": hit["score"] if hit else None,
                "snippet": hit["snippet"] if hit else "",
                "top1_score": evidence[0]["score"] if evidence else None,
            }
        )

    out_of_domain = []
    for index, case in enumerate(OUT_OF_DOMAIN_CASES, start=1):
        evidence = retrieve_with_evidence(
            case["query"], top_k=top_k, recall_k=recall_k, rerank=rerank
        )
        top1 = evidence[0] if evidence else None
        out_of_domain.append(
            {
                "index": index,
                "topic": case["topic"],
                "query": case["query"],
                "expected_relevant": case["expected_relevant"],
                "top1_score": top1["score"] if top1 else None,
                "top1_source": top1["source"] if top1 else "",
                "top1_snippet": top1["snippet"] if top1 else "",
                "top4": evidence,
            }
        )

    return {
        "top_k": top_k,
        "rerank": rerank,
        "domain": domain,
        "hard": hard,
        "out": out_of_domain,
    }


def metrics(evaluation: dict) -> dict:
    domain = evaluation["domain"]
    hard = evaluation["hard"]
    out = evaluation["out"]
    top_k = evaluation["top_k"]
    domain_ranks = [item["rank"] for item in domain]
    hard_ranks = [item["rank"] for item in hard]
    domain_recall1 = sum(1 for rank in domain_ranks if rank == 1) / len(domain)
    domain_recall4 = sum(
        1 for rank in domain_ranks if rank is not None and rank <= top_k
    ) / len(domain)
    domain_mrr = sum(
        1 / rank for rank in domain_ranks if rank is not None
    ) / len(domain)
    hard_recall4 = sum(
        1 for rank in hard_ranks if rank is not None and rank <= top_k
    ) / len(hard)
    combined_recall4 = (
        sum(1 for rank in domain_ranks if rank is not None and rank <= top_k)
        + sum(1 for rank in hard_ranks if rank is not None and rank <= top_k)
    ) / (len(domain) + len(hard))
    domain_scores = [
        item["score"] for item in domain if item["score"] is not None
    ]
    out_scores = [
        item["top1_score"] for item in out if item["top1_score"] is not None
    ]
    domain_min = min(domain_scores) if domain_scores else None
    out_max = max(out_scores) if out_scores else None
    if domain_min is not None and out_max is not None and domain_min > out_max:
        threshold = round((domain_min + out_max) / 2, 4)
        suggestion = (
            f"从分数上看，可在 ({out_max:.4f}, {domain_min:.4f}) 之间考虑阈值，"
            f"例如 {threshold:.4f}。仅建议，本轮不实施。"
        )
    else:
        suggestion = (
            f"域内最低分 {domain_min:.4f} <= 域外最高分 {out_max:.4f}，"
            f"重叠区间为 [{domain_min:.4f}, {out_max:.4f}]；"
            "没有非重叠的可过滤区间，不建议只靠单一相似度阈值做硬过滤。"
        )
    return {
        "domain_recall1": domain_recall1,
        "domain_recall4": domain_recall4,
        "domain_mrr": domain_mrr,
        "hard_recall4": hard_recall4,
        "combined_recall4": combined_recall4,
        "domain_min": domain_min,
        "out_max": out_max,
        "suggestion": suggestion,
    }


def render_report(
    evaluation: dict,
    stats: dict,
    baseline: dict | None = None,
    baseline_stats: dict | None = None,
) -> str:
    domain = evaluation["domain"]
    hard = evaluation["hard"]
    out = evaluation["out"]
    top_k = evaluation["top_k"]
    mode = "向量召回 + LLM 重排" if evaluation.get("rerank") else "仅向量召回"
    lines = [
        "# RAG 检索评测报告",
        "",
        "> 注意：当前知识库只有 **11 个片段**，Recall@4 的参考价值有限；",
        "> 主要看 Recall@1、MRR，以及域外问题是否得到低分。",
        "",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 检索模式：{mode}",
        "- 评测方式：直接调用 `retrieve_with_evidence`；重排模式会额外调用一次 LLM",
        f"- Top-K：{top_k}",
        f"- 域内题：{len(domain)}；困难题：{len(hard)}；域外题：{len(out)}",
        "",
        "## 汇总指标",
        "",
        "| 指标 | 数值 |",
        "| --- | --- |",
        f"| 域内 Recall@1 | {stats['domain_recall1']:.2f} |",
        f"| 域内 Recall@{top_k} | {stats['domain_recall4']:.2f} |",
        f"| 域内 MRR | {stats['domain_mrr']:.4f} |",
        f"| 困难题 Recall@{top_k} | {stats['hard_recall4']:.2f} |",
        f"| 域内+困难合并 Recall@{top_k} | {stats['combined_recall4']:.2f} |",
        f"| 域内最低命中分 | {stats['domain_min']:.4f} |",
        f"| 域外最高 top-1 分 | {stats['out_max']:.4f} |",
        "",
    ]

    if baseline is not None and baseline_stats is not None:
        lines.extend(
            [
                "## 重排前后对比",
                "",
                "| 指标 | 仅向量召回 | 向量召回 + LLM 重排 | 变化 |",
                "| --- | --- | --- | --- |",
            ]
        )
        rows = [
            ("域内 Recall@1", "domain_recall1", 2),
            (f"域内 Recall@{top_k}", "domain_recall4", 2),
            ("域内 MRR", "domain_mrr", 4),
            (f"困难题 Recall@{top_k}", "hard_recall4", 2),
            (f"合并 Recall@{top_k}", "combined_recall4", 2),
        ]
        for label, key, digits in rows:
            before = baseline_stats[key]
            after = stats[key]
            delta = after - before
            sign = "+" if delta >= 0 else ""
            lines.append(
                f"| {label} | {before:.{digits}f} | {after:.{digits}f} | "
                f"{sign}{delta:.{digits}f} |"
            )
        lines.extend(
            [
                "",
                "> Recall@K 是排序任务的天花板指标，重排不增删候选；"
                "重排真正影响的是 **Recall@1 与 MRR**，即把正确片段提到更靠前的位置。",
                "",
            ]
        )

    lines.extend(
        [
            "## 建议阈值（仅建议，不实施）",
            "",
            stats["suggestion"],
            "",
            "## 域内 20 条",
            "",
            "| # | 主题 | Query | 命中 | Rank | Source | Score |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for item in domain:
        score = f"{item['score']:.4f}" if item["score"] is not None else "-"
        lines.append(
            f"| {item['index']} | {item['topic']} | {item['query']} | "
            f"{'是' if item['hit'] else '否'} | {item['rank'] or '-'} | "
            f"{item['source'] or '-'} | {score} |"
        )

    lines.extend(
        [
            "",
            "## 困难口语题 6 条",
            "",
            "| # | 主题 | Query | 命中 | Rank | Source | Score |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for item in hard:
        score = f"{item['score']:.4f}" if item["score"] is not None else "-"
        lines.append(
            f"| {item['index']} | {item['topic']} | {item['query']} | "
            f"{'是' if item['hit'] else '否'} | {item['rank'] or '-'} | "
            f"{item['source'] or '-'} | {score} |"
        )

    lines.extend(
        [
            "",
            "## 域外问题 4 条",
            "",
            "| # | 主题 | Query | Top-1 Score | Top-1 Source | Top-1 前 40 字 | expected_relevant |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for item in out:
        snippet = (
            item["top1_snippet"][:40].replace("\n", " ").replace("|", "\\|")
            if item["top1_snippet"]
            else ""
        )
        score = f"{item['top1_score']:.4f}" if item["top1_score"] is not None else "-"
        lines.append(
            f"| {item['index']} | {item['topic']} | {item['query']} | "
            f"{score} | {item['top1_source'] or '-'} | {snippet} | "
            f"{'false' if item['expected_relevant'] is False else 'true'} |"
        )

    lines.extend(
        [
            "",
            "## 域外 Top-4 明细（人工判定均为不相关）",
            "",
            "| # | Rank | Source | Score | 片段前 40 字 | expected_relevant |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for item in out:
        for rank, candidate in enumerate(item["top4"], start=1):
            snippet = (
                candidate["snippet"][:40].replace("\n", " ").replace("|", "\\|")
            )
            lines.append(
                f"| {item['index']} | {rank} | {candidate['source']} | "
                f"{candidate['score']:.4f} | {snippet} | false |"
            )

    misses = [item for item in domain if not item["hit"]]
    misses.extend(item for item in hard if not item["hit"])
    lines.extend(["", "## 未命中原因分析", ""])
    if not misses:
        lines.append("域内与困难题全部命中。")
    else:
        for item in misses:
            lines.append(
                f"- **#{item['index']} {item['topic']}**：`{item['query']}`。"
                f"Top-{top_k} 中没有片段同时包含 {item.get('expect_any') or []}；"
                "可能是自然问法与知识库措辞距离较远。"
            )

    coverage: dict[str, list[int]] = defaultdict(list)
    for item in domain:
        coverage[item["topic"]].append(item["index"])
    lines.extend(["", "## 域内主题覆盖", "", "| 二级标题 | 覆盖题目 |", "| --- | --- |"])
    for topic, indexes in coverage.items():
        lines.append(f"| {topic} | {', '.join(f'#{i}' for i in indexes)} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate RAG retrieval quality")
    parser.add_argument("--top-k", type=int, default=4, help="top-k retrieval count")
    parser.add_argument(
        "--recall-k",
        type=int,
        default=None,
        help="recall candidate count before rerank (default: settings.rag_recall_k)",
    )
    parser.add_argument(
        "--no-rerank",
        dest="rerank",
        action="store_false",
        help="disable LLM rerank, vector recall only",
    )
    parser.add_argument(
        "--compare",
        action="store_true",
        help="run vector-only and rerank, then write a comparison report",
    )
    parser.set_defaults(rerank=None)
    args = parser.parse_args()
    if args.top_k <= 0:
        raise SystemExit("--top-k must be positive")
    if args.recall_k is not None and args.recall_k <= 0:
        raise SystemExit("--recall-k must be positive")
    validate_hard_queries()

    baseline = None
    baseline_stats = None
    if args.compare:
        print("[1/2] 仅向量召回 ...", flush=True)
        baseline = evaluate(args.top_k, rerank=False, recall_k=args.recall_k)
        baseline_stats = metrics(baseline)
        print("[2/2] 向量召回 + LLM 重排 ...", flush=True)
        evaluation = evaluate(args.top_k, rerank=True, recall_k=args.recall_k)
    else:
        evaluation = evaluate(args.top_k, rerank=args.rerank, recall_k=args.recall_k)

    stats = metrics(evaluation)
    report = render_report(evaluation, stats, baseline, baseline_stats)
    output_path = Path(__file__).resolve().parents[1] / "data" / "eval_report.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")

    mode = "COMPARE" if args.compare else ("RERANK" if evaluation["rerank"] else "VECTOR_ONLY")
    if baseline_stats is not None:
        print(
            f"BASELINE DOMAIN_RECALL@1={baseline_stats['domain_recall1']:.2f} "
            f"DOMAIN_MRR={baseline_stats['domain_mrr']:.4f} "
            f"BASELINE_DOMAIN_RECALL@{args.top_k}={baseline_stats['domain_recall4']:.2f}"
        )
    print(
        f"MODE={mode} "
        "CASES=30 "
        f"TOP_K={args.top_k} "
        f"DOMAIN_RECALL@1={stats['domain_recall1']:.2f} "
        f"DOMAIN_RECALL@{args.top_k}={stats['domain_recall4']:.2f} "
        f"DOMAIN_MRR={stats['domain_mrr']:.4f} "
        f"HARD_RECALL@{args.top_k}={stats['hard_recall4']:.2f} "
        f"COMBINED_RECALL@{args.top_k}={stats['combined_recall4']:.2f} "
        f"DOMAIN_MIN={stats['domain_min']:.4f} "
        f"OUT_MAX={stats['out_max']:.4f}"
    )
    print(stats["suggestion"])
    print("| # | 类型 | 主题 | Query | 命中 | Rank | Source | Score |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for kind, items in (("域内", evaluation["domain"]), ("困难", evaluation["hard"])):
        for item in items:
            score = f"{item['score']:.4f}" if item["score"] is not None else "-"
            print(
                f"| {item['index']} | {kind} | {item['topic']} | {item['query']} | "
                f"{'是' if item['hit'] else '否'} | {item['rank'] or '-'} | "
                f"{item['source'] or '-'} | {score} |"
            )
    for item in evaluation["out"]:
        score = f"{item['top1_score']:.4f}" if item["top1_score"] is not None else "-"
        print(
            f"| {item['index']} | 域外 | {item['topic']} | {item['query']} | "
            f"false | - | {item['top1_source'] or '-'} | {score} |"
        )
    print(f"REPORT={output_path}")


if __name__ == "__main__":
    main()
