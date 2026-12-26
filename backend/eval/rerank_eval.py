"""真实 cross-encoder rerank 评估：关键词重排 vs qwen3-rerank。

与 run_eval.py 共用同一套 12 题 QA 与页面级指标；不可用时自动降级为关键词并如实报告。
用法：
    cd backend && python eval/rerank_eval.py
产出：
    eval/rerank_eval_report.json
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..")
sys.path.insert(0, BACKEND)

import llm  # noqa: E402
import pdf_parser  # noqa: E402
import rerank  # noqa: E402
from vectorstore import VectorStore  # noqa: E402

# 与 run_eval.py 保持同一 offline sparse 基线；rerank API 仍由 rerank 模块直接读 Key。
llm.API_KEY = None

V7 = os.path.join(BACKEND, "..", "pdf", "1706.03762v7.pdf")
if not os.path.exists(V7):
    V7 = os.path.join(BACKEND, "papers", "6ac088d680", "1706.03762v7.pdf")


def _norm(t):
    return " ".join((t or "").split()).strip()


def gold_pages(chunks, span):
    s = _norm(span).lower()
    return sorted({c["page"] for c in chunks if s and s in _norm(c["text"]).lower()})


def dcg(rel):
    import math
    return sum(r / math.log2(i + 2) for i, r in enumerate(rel))


def idcg(gold_count, k=5):
    import math
    n = min(gold_count, k)
    return sum(1.0 / math.log2(i + 2) for i in range(n))


def metrics(hits, gp):
    pages, seen = [], set()
    for h in hits:
        p = h["page"]
        if p not in seen:
            seen.add(p)
            pages.append(p)
    rel = [1 if p in gp else 0 for p in pages]
    mrr = 0.0
    for i, r in enumerate(rel):
        if r:
            mrr = 1.0 / (i + 1)
            break
    ndcg5 = (dcg(rel[:5]) / idcg(len(gp), 5)) if idcg(len(gp), 5) > 0 else 0.0
    return {
        "recall@5": 1 if any(rel[:5]) else 0,
        "recall@10": 1 if any(rel[:10]) else 0,
        "mrr": round(mrr, 4),
        "nDCG@5": round(ndcg5, 4),
    }


def main():
    parse = pdf_parser.parse_pdf(V7)
    vs = VectorStore(dense_weight=0.6)
    vs.add_paper("v7", "Attention Is All You Need", parse["chunks"])
    qa = json.load(open(os.path.join(HERE, "qa_set.json"), encoding="utf-8"))
    rows = []
    for item in qa:
        gp = gold_pages(parse["chunks"], item["span"])
        if not gp:
            continue
        base = vs.search(item["query"], top_k=10)
        t0 = time.time()
        kw = rerank.rerank(item["query"], base, top_n=10, use_cross_encoder=False)
        t1 = time.time()
        cross = rerank.rerank(item["query"], base, top_n=10, use_cross_encoder=True)
        t2 = time.time()
        rows.append({
            "query": item["query"],
            "gold_pages": gp,
            "keyword": metrics(kw, gp),
            "cross_encoder": metrics(cross, gp),
            "keyword_seconds": round(t1 - t0, 3),
            "cross_encoder_seconds": round(t2 - t1, 3),
            "cross_encoder_model": cross[0].get("rerank_model", "") if cross else "",
            "top5_cross_encoder": [
                {"page": h["page"], "rerank_score": round(h.get("rerank_score", 0), 4)}
                for h in cross[:5]
            ],
        })
    n = len(rows) or 1

    def avg(key, sub):
        return round(sum(r[key][sub] for r in rows) / n, 4)

    report = {
        "n_queries": len(rows),
        "cross_encoder_available": rerank.cross_encoder_available(),
        "rerank_model": rerank.active_model(),
        "keyword_metrics": {k: avg("keyword", k) for k in ("recall@5", "recall@10", "mrr", "nDCG@5")},
        "cross_encoder_metrics": {k: avg("cross_encoder", k) for k in ("recall@5", "recall@10", "mrr", "nDCG@5")},
        "avg_keyword_seconds": round(sum(r["keyword_seconds"] for r in rows) / n, 3),
        "avg_cross_encoder_seconds": round(sum(r["cross_encoder_seconds"] for r in rows) / n, 3),
        "note": (
            "同一 v7 文档、同一 12 题 QA、同一 sparse 检索结果；"
            "关键词重排为离线基线，cross_encoder 为 DashScope qwen3-rerank（若不可用会自动降级，"
            "此时两组结果相同且 cross_encoder_available=false）。"
        ),
        "rows": rows,
    }
    with open(os.path.join(HERE, "rerank_eval_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
