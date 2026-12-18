"""
rerank.py — 两阶段检索的重排层（P2-2）

- 当前默认：离线关键词重叠 + 原始混合分（确定性、可复现、可解释）；
- 预留 cross-encoder / gte-rerank 接入点（有 API 或本地模型时启用），
  不可用时原样降级，不影响服务可用性。
"""
import os
import re

RERANK_MODEL = os.getenv("RERANK_MODEL", "").strip()  # 如 gte-rerank / bge-reranker-base


def _norm(t):
    return re.sub(r"\s+", " ", t or "").strip()


def cross_encoder_available():
    """是否有真正的 cross-encoder 能力（留作接入点）。"""
    return bool(RERANK_MODEL)


def rerank(query, hits, top_n=5):
    """对召回的 hits 重排；无重排能力时按「关键词重叠 + 原始分」轻量排序。"""
    if not hits:
        return hits
    q = _norm(query).lower()
    qterms = set(q.split())
    scored = []
    for h in hits:
        t = _norm(h.get("text", "")).lower()
        overlap = len(qterms & set(t.split()))
        score = float(h.get("score", 0.0)) + 0.02 * overlap
        scored.append((score, h))
    scored.sort(key=lambda x: -x[0])
    return [h for _, h in scored][:top_n]
