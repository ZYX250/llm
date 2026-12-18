"""P2-2 检索评测：在 v7 上对固定 QA 集计算 recall@5/10、MRR、nDCG@5（离线 sparse）。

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

import pdf_parser  # noqa: E402
import rerank  # noqa: E402
from vectorstore import VectorStore  # noqa: E402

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
        hits = vs.search(item["query"], top_k=10)
        hits = rerank.rerank(item["query"], hits, top_n=10)
        pages = [h["page"] for h in hits]
        # 页面级去重：同一页多个 chunk 只计一次，保证 nDCG ≤ 1
        seen = set()
        dedup = []
        for p in pages:
            if p not in seen:
                seen.add(p)
                dedup.append(p)
        pages = dedup
        rel = [1 if p in gp else 0 for p in pages]
        mrr = 0.0
        for i, r in enumerate(rel):
            if r:
                mrr = 1.0 / (i + 1)
                break
        ndcg5 = (dcg(rel[:5]) / idcg(len(gp), 5)) if idcg(len(gp), 5) > 0 else 0.0
        rows.append({
            "query": item["query"],
            "resolvable": True,
            "gold_pages": gp,
            "hits_top5": [{"page": h["page"], "score": round(h["score"], 3)} for h in hits[:5]],
            "recall@5": 1 if any(rel[:5]) else 0,
            "recall@10": 1 if any(rel[:10]) else 0,
            "mrr": round(mrr, 4),
            "nDCG@5": round(ndcg5, 4),
        })

    resolvable = [r for r in rows if r.get("resolvable")]
    n = len(resolvable) or 1
    report = {
        "n_queries": len(qa),
        "n_resolvable": len(resolvable),
        "recall@5": round(sum(r["recall@5"] for r in resolvable) / n, 4),
        "recall@10": round(sum(r["recall@10"] for r in resolvable) / n, 4),
        "mrr": round(sum(r["mrr"] for r in resolvable) / n, 4),
        "nDCG@5": round(sum(r["nDCG@5"] for r in resolvable) / n, 4),
        "rerank_model": rerank.RERANK_MODEL or "offline-keyword",
        "rows": rows,
    }
    os.makedirs(HERE, exist_ok=True)
    with open(os.path.join(HERE, "eval_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
