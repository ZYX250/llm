"""
rerank.py — 两阶段检索的重排层（P2-2）

- 默认启用真实 cross-encoder reranker：DashScope `qwen3-rerank`
  （API 需要 `DASHSCOPE_API_KEY`；调用失败/无 Key 时自动降级）；
- 离线兜底：关键词重叠 + 原始混合分（确定性、可复现、可解释）；
- 通过环境变量控制：
    RERANK_MODEL      模型名，默认 qwen3-rerank；设为空/offline 可关闭 API
    RERANK_URL        重排接口地址（默认 DashScope 文本重排地址）
    RERANK_TIMEOUT    单次请求超时秒数，默认 30
    RERANK_INSTRUCT   可选检索任务指令（qwen3-rerank 支持）
"""
import os
import re

import requests
from dotenv import load_dotenv

load_dotenv()

DEFAULT_RERANK_URL = (
    "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank"
)
DEFAULT_RERANK_MODEL = "qwen3-rerank"
DEFAULT_INSTRUCT = (
    "Given a research question, retrieve relevant scientific paper passages "
    "that directly answer or support it."
)


def _model():
    raw = os.getenv("RERANK_MODEL", DEFAULT_RERANK_MODEL)
    return raw.strip()


def _api_key():
    return os.getenv("DASHSCOPE_API_KEY", "").strip()


def active_model():
    """实际会生效的 rerank 模型；不会调用任何网络。"""
    return _model() if cross_encoder_available() else "offline-keyword"


# 兼容旧代码/报告里的字段名；实际可用性以 cross_encoder_available() 为准。
RERANK_MODEL = _model()


def _norm(t):
    return re.sub(r"\s+", " ", t or "").strip()


def cross_encoder_available():
    """是否具备真实的 cross-encoder rerank 能力（模型配置 + API Key）。"""
    return bool(_model() and _api_key())


def _keyword_rerank(query, hits, top_n):
    """离线兜底：关键词重叠 + 原始混合分。"""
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


def _api_rerank(query, hits, top_n):
    """调用 DashScope qwen3-rerank 做真正的 cross-encoder 重排。

    返回按 relevance_score 降序排列的 hit 副本（附加 rerank_score 字段）；
    任何不符合预期的响应都会抛异常，由 rerank() 统一降级到关键词排序。
    """
    model = _model()
    url = os.getenv("RERANK_URL", DEFAULT_RERANK_URL).strip() or DEFAULT_RERANK_URL
    timeout = float(os.getenv("RERANK_TIMEOUT", "30") or 30)
    instruct = os.getenv("RERANK_INSTRUCT", DEFAULT_INSTRUCT).strip() or DEFAULT_INSTRUCT
    docs = []
    for h in hits:
        # qwen3-rerank 单条文档上限 4000 token；这里留出安全余量（英文/中文都足够）。
        docs.append(_norm(h.get("text", ""))[:8000] or " ")
    payload = {
        "model": model,
        "input": {"query": _norm(query)[:4000], "documents": docs},
        "parameters": {
            "top_n": min(max(int(top_n), 1), len(hits)),
            "return_documents": False,
            "instruct": instruct,
        },
    }
    resp = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {_api_key()}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"rerank HTTP {resp.status_code}")
    data = resp.json()
    results = (data.get("output") or {}).get("results") or []
    ranked = []
    seen = set()
    for r in sorted(results, key=lambda x: float(x.get("relevance_score", 0)), reverse=True):
        idx = r.get("index")
        if not isinstance(idx, int) or idx < 0 or idx >= len(hits) or idx in seen:
            continue
        seen.add(idx)
        h = dict(hits[idx])
        h["rerank_score"] = float(r.get("relevance_score", 0))
        h["rerank_model"] = model
        ranked.append(h)
    if not ranked:
        raise RuntimeError("rerank response has no usable results")
    return ranked


def rerank(query, hits, top_n=5, use_cross_encoder=True):
    """对召回的 hits 重排；优先真实 cross-encoder，失败时自动降级关键词排序。"""
    if not hits:
        return hits
    if use_cross_encoder and cross_encoder_available():
        try:
            out = _api_rerank(query, hits, top_n)
            if out:
                return out[:top_n]
        except Exception:
            # 外部 API 不可用不影响检索主链路；降级结果与旧版完全一致。
            pass
    return _keyword_rerank(query, hits, top_n)
