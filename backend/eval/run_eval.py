"""P2-2 检索评测：在 v7 上对固定 QA 集计算 recall@5/10、MRR、nDCG@5（离线 sparse）。

同时输出「不重排 / 重排」两组指标，作为 rerank 的离线消融。
用法：cd backend && python eval/run_eval.py
产出：eval/eval_report.json
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..")
sys.path.insert(0, BACKEND)

import llm  # noqa: E402
import pdf_parser  # noqa: E402
import rerank  # noqa: E402
from vectorstore import VectorStore  # noqa: E402

# 本脚本声明为离线 sparse 基线：即使本机 .env 提供了 Key，也不让 dense 参与，
# 否则相同命令会因环境不同得到不同指标，CI 与本地不可比。
llm.API_KEY = None

V7 = os.path.join(BACKEND, "..", "pdf", "1706.03762v7.pdf")
if not os.path.exists(V7):
    V7 = os.path.join(BACKEND, "papers", "6ac088d680", "1706.03762v7.pdf")


def _norm(t):
    return re.sub(r"\s+", " ", t or "").strip()


def gold_pages(chunks, span):
    s = _norm(span).lower()
    pages = set()
    for c in chunks:
        if s and s in _norm(c["text"]).lower():
            pages.add(c["page"])
    return sorted(pages)


def dcg(rel):
    return sum(r / math.log2(i + 2) for i, r in enumerate(rel))


def idcg(gold_count, k=5):
    n = min(gold_count, k)
    return sum(1.0 / math.log2(i + 2) for i in range(n))


def metrics(hits, gp):
    """页面级去重后的检索指标；同一页多个 chunk 只计一次，保证 nDCG ≤ 1。"""
    pages = []
    seen = set()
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


def summarize(rows, key):
    rs = [r for r in rows if r.get("resolvable")]
    n = len(rs) or 1
    return {k: round(sum(r[key][k] for r in rs) / n, 4)
            for k in ("recall@5", "recall@10", "mrr", "nDCG@5")}


def main():
    parse = pdf_parser.parse_pdf(V7)
    vs = VectorStore(dense_weight=0.6)
    vs.add_paper("v7", "Attention Is All You Need", parse["chunks"])

    qa = json.load(open(os.path.join(HERE, "qa_set.json"), encoding="utf-8"))
    rows = []
    for item in qa:
        gp = gold_pages(parse["chunks"], item["span"])
        if not gp:
            rows.append({"query": item["query"], "resolvable": False, "gold_pages": []})
            continue
        base_hits = vs.search(item["query"], top_k=10)
        # 该报告是 CI 可复现的离线基线：显式关闭 API cross-encoder，使用关键词重排。
        rr_hits = rerank.rerank(item["query"], base_hits, top_n=10, use_cross_encoder=False)
        rows.append({
            "query": item["query"],
            "resolvable": True,
            "gold_pages": gp,
            "without_rerank": metrics(base_hits, gp),
            "with_rerank": metrics(rr_hits, gp),
            "hits_top5_without_rerank": [{"page": h["page"], "score": round(h["score"], 3)}
                                         for h in base_hits[:5]],
            "hits_top5": [{"page": h["page"], "score": round(h["score"], 3)}
                          for h in rr_hits[:5]],
        })

    with_metrics = summarize(rows, "with_rerank")
    without_metrics = summarize(rows, "without_rerank")
    n_resolvable = sum(1 for r in rows if r.get("resolvable"))
    report = {
        "n_queries": len(qa),
        "n_resolvable": n_resolvable,
        # 兼容原有字段：顶层指标 = 重排后的结果
        "recall@5": with_metrics["recall@5"],
        "recall@10": with_metrics["recall@10"],
        "mrr": with_metrics["mrr"],
        "nDCG@5": with_metrics["nDCG@5"],
        "with_rerank": with_metrics,
        "without_rerank": without_metrics,
        "delta": {k: round(with_metrics[k] - without_metrics[k], 4) for k in with_metrics},
        "rerank_model": "offline-keyword",
        "rows": rows,
    }
    os.makedirs(HERE, exist_ok=True)
    with open(os.path.join(HERE, "eval_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
