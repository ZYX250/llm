"""
idea_validation.py — 程序化校验 Future Work idea 是否已被后续论文解决

与「在 prompt 里让大模型自己排除旧 idea」不同，这里是可复核的程序判定：
1. 用 idea 关键词到 arXiv 按提交时间倒序检索候选；
2. 只保留不早于来源论文年份的候选，并排除同题版本/原论文本身；
3. 对「idea 文本 ↔ 候选标题+摘要」计算语义相似度：优先 embedding 余弦，
   不可用时降级为词集合余弦；
4. 相似度达到阈值即判「可能已被解决」，输出最大相似度、命中候选与理由。
"""
import os
import re

import arxiv_engine
import llm

EMBED_THRESHOLD = float(os.getenv("IDEA_SOLVED_SIM", "0.72"))
LEXICAL_THRESHOLD = float(os.getenv("IDEA_SOLVED_LEX_SIM", "0.46"))

_STOP = {
    "the", "and", "for", "with", "that", "this", "our", "are", "was", "were",
    "has", "have", "had", "not", "but", "from", "into", "over", "such", "will",
    "can", "may", "also", "more", "paper", "work", "future", "investigate",
    "explore", "study", "extend", "apply", "improve", "propose", "could",
    "should", "would", "using", "used", "based",
}


def _norm(t):
    return re.sub(r"\s+", " ", (t or "").lower()).strip()


def _tokens(t):
    return {w for w in re.findall(r"[a-z][a-z0-9_\-]{2,}", (t or "").lower())
            if w not in _STOP}


def _lexical_sim(a, b):
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / ((len(ta) * len(tb)) ** 0.5)


def _cosine(u, v):
    dot = sum(x * y for x, y in zip(u, v, strict=False))
    nu = sum(x * x for x in u) ** 0.5
    nv = sum(y * y for y in v) ** 0.5
    return dot / (nu * nv) if nu and nv else 0.0


def _year_of(item):
    m = re.match(r"(\d{4})", str(item.get("published") or ""))
    return int(m.group(1)) if m else None


def _source_year_num(y):
    s = str(y or "")
    m = re.search(r"(19|20)\d{2}", s)
    if m:
        return int(m.group(0))
    m = re.match(r"^(\d{2})$", s)
    if m:
        return 2000 + int(m.group(1))
    return None


def _default_search(query, max_results=5, sort_by="submittedDate"):
    return arxiv_engine.search(query, max_results=max_results, sort_by=sort_by)


def _query_of(idea):
    """把 idea 关键词转成 arXiv 布尔查询，避免整串关键词被当成精确短语。"""
    return arxiv_engine.idea_query(idea.get("keywords") or [], idea.get("text") or "", max_terms=4)


def validate_idea(idea, source_title="", source_year="", searcher=None,
                  embed_fn=None, max_results=5, embed_threshold=None,
                  lexical_threshold=None):
    """校验单条 idea，返回 status / max_similarity / method / candidates / reason。"""
    text = (idea.get("text") or "").strip()
    if not text:
        return {"status": "仍开放", "reason": "idea 为空", "max_similarity": 0.0,
                "candidates": [], "method": "none"}
    search = searcher or _default_search
    try:
        q = _query_of(idea)
        items = search(q, max_results=max_results, sort_by="submittedDate") or []
        if not items:
            # AND 组合太严格时退回 OR，避免整串关键词零命中被误读为“仍开放”
            q2 = arxiv_engine.idea_query(idea.get("keywords") or [], idea.get("text") or "",
                                         max_terms=4, mode="or")
            if q2 and q2 != q:
                items = search(q2, max_results=max_results, sort_by="submittedDate") or []
    except Exception as e:
        return {"status": "待人工确认", "reason": f"检索失败：{e}", "max_similarity": 0.0,
                "candidates": [], "method": "none"}
    src_year = _source_year_num(source_year)
    src_title = _norm(source_title)
    cands = []
    for it in items:
        title = it.get("title") or ""
        if src_title and _norm(title) == src_title:
            continue
        y = _year_of(it)
        if src_year and y and y < src_year:
            continue
        cands.append((it, title + " " + (it.get("abstract") or "")))
    if not cands:
        return {"status": "仍开放", "reason": "未找到来源论文之后的相关候选",
                "max_similarity": 0.0, "candidates": [], "method": "none",
                "date_filter": bool(src_year)}

    method = "lexical"
    sims = None
    if embed_fn is not None:
        try:
            vectors = embed_fn([text] + [c[1] for c in cands])
            if vectors and len(vectors) == len(cands) + 1:
                sims = [_cosine(vectors[0], vectors[i + 1]) for i in range(len(cands))]
                method = "embedding"
        except Exception:
            sims = None
    if sims is None:
        seed = text + " " + " ".join(idea.get("keywords") or [])
        sims = [_lexical_sim(seed, c[1]) for c in cands]
        method = "lexical"

    if method == "embedding":
        thr = float(embed_threshold if embed_threshold is not None else EMBED_THRESHOLD)
    else:
        thr = float(lexical_threshold if lexical_threshold is not None else LEXICAL_THRESHOLD)

    ranked = sorted(range(len(cands)), key=lambda i: -sims[i])
    best = ranked[0]
    best_sim = sims[best]
    candidates = []
    for i in ranked[:3]:
        it = cands[i][0]
        candidates.append({
            "title": it.get("title", ""),
            "url": it.get("url", ""),
            "published": it.get("published", ""),
            "similarity": round(float(sims[i]), 4),
            "reproducible": bool(it.get("reproducible") or it.get("github")),
            "authors": (it.get("authors") or [])[:4],
        })
    solved = best_sim >= thr
    reason = (
        f"后续候选《{candidates[0]['title'][:60]}》与 idea 相似度 {best_sim:.3f}"
        f"{'≥' if solved else '<'}阈值 {thr:.2f}"
        + ("，判定为可能已被解决" if solved else "，未发现足够相似的解决性工作")
    )
    return {
        "status": "可能已被解决" if solved else "仍开放",
        "max_similarity": round(float(best_sim), 4),
        "threshold": round(thr, 4),
        "method": method,
        "reason": reason,
        "candidates": candidates,
        "date_filter": bool(src_year),
    }


def validate_ideas(ideas, source_title="", source_year="", limit=8, **kwargs):
    """批量校验（默认最多 limit 条），每条保留原 idea 字段并合并校验结果。"""
    out = []
    for idea in (ideas or [])[: max(1, int(limit))]:
        try:
            res = validate_idea(idea, source_title=source_title,
                                source_year=source_year, **kwargs)
        except Exception as e:
            res = {"status": "待人工确认", "reason": str(e), "max_similarity": 0.0,
                   "candidates": []}
        out.append({**idea, **res})
    return out


def default_embed_fn():
    """有配置 API Key 时返回 embedding 函数，否则 None（调用方走词集合降级）。"""
    return llm.embed_texts if getattr(llm, "API_KEY", None) else None
