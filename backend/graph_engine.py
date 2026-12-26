"""
graph_engine.py — 局域引用图谱挖掘
两类边：
  1) 引用边 cites  —— 论文 A 的 References 文本里命中库内论文 B 的标题词；
  2) 版本边 version —— 同一篇论文的不同版本（同 arXiv ID 或标题高度相似）。
用 NetworkX 计算 PageRank / 出入度，挖掘“基石论文”与“边缘衍生论文”。
"""
import difflib
import re

import networkx as nx
import numpy as np

ARXIV_ID_RE = re.compile(r"(\d{4}\.\d{4,5})")
VERSION_SIM_MIN = 0.85   # 标题归一化后的相似度阈值


def _title_words(title):
    return set(re.findall(r"[a-zA-Z][a-zA-Z0-9_\-]{2,}", title.lower()))


def _norm_title(t):
    """归一化标题：小写、只留字母数字、压空白，便于跨版本比较。"""
    t = re.sub(r"[^a-z0-9 ]+", " ", (t or "").lower())
    return re.sub(r"\s+", " ", t).strip()


def _arxiv_id(text):
    """从文件名/路径里取 arXiv ID，如 1706.03762v1.pdf -> 1706.03762。"""
    m = ARXIV_ID_RE.search(text or "")
    return m.group(1) if m else ""


def _title_sim(a, b):
    """标题相似度：完全相同 1.0、包含关系 0.95、否则用序列相似度。"""
    na, nb = _norm_title(a), _norm_title(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if na in nb or nb in na:
        return 0.95
    return difflib.SequenceMatcher(None, na, nb).ratio()


# 实质引用上下文线索词：出现这些词的引用句更可能是「方法/实验层面」的引用
CITE_CUES = (
    "use", "using", "used", "extend", "extends", "based on", "follow", "similar",
    "unlike", "compare", "outperform", "improve", "improves", "adopt", "employ",
    "method", "approach", "build", "leverage", "rely on", "inspired by",
)


def _body_before_refs(full_text):
    """取 Abstract 之后、References 之前的正文，避免把参考文献列表本身算作引用出现。"""
    t = full_text or ""
    cut = None
    for mm in re.finditer(r"(?im)^[ \t]*(references|bibliography|参考文献)[ \t]*$", t):
        if mm.start() > len(t) * 0.25:
            cut = mm.start()
            break
    return t[:cut] if cut is not None else t


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+|\n+", text or "") if s.strip()]


def _citation_quality(body, ref, title, cites_numeric):
    """计算一条引用的「含金量」（程序判定，可复核）。

    - 正文用 [n] 数字引用：按参考文献 idx 在正文里数命中次数；
    - 作者-年份 / 无编号引用：按被引论文标题词命中句子数近似；
    - 能判定且正文 0 次提及 → perfunctory（应付式引用，图谱中剔除）；
    - 正文提及 >=2 次或存在实质上下文句 → core；否则 normal；
    - 缺少正文文本 → unknown（不过滤，避免误杀）。
    """
    if not body:
        return {"level": "unknown", "body_mentions": 0, "score": 0.5,
                "contexts": [], "filtered": False}
    idx = str(ref.get("idx") or "").strip()
    contexts = []
    mentions = 0
    if idx.isdigit() and cites_numeric:
        ctx_re = re.compile(r"\[\s*" + re.escape(idx) + r"\s*(?:[,，\-–]\s*\d+\s*)*\]")
        for s in _sentences(body):
            hits = len(ctx_re.findall(s))
            if hits:
                mentions += hits
                contexts.append(s[:240])
    title_terms = [w for w in re.findall(r"[a-zA-Z][a-zA-Z0-9_\-]{2,}", (title or "").lower())
                   if w not in {"the", "and", "for", "with", "from", "into", "over",
                                "are", "was", "were", "that", "this"}]
    if mentions == 0 and len(title_terms) >= 3:
        need = max(2, int(len(title_terms) * 0.7))
        for s in _sentences(body):
            low = s.lower()
            if sum(1 for w in set(title_terms) if w in low) >= need:
                mentions += 1
                contexts.append(s[:240])
    if mentions == 0:
        if cites_numeric and idx.isdigit():
            return {"level": "perfunctory", "body_mentions": 0, "score": 0.0,
                    "contexts": [], "filtered": True}
        return {"level": "unknown", "body_mentions": 0, "score": 0.5,
                "contexts": [], "filtered": False}
    substantive = sum(1 for c in contexts
                      if len(c) >= 40 and any(cue in c.lower() for cue in CITE_CUES))
    score = min(1.0, 0.4 + 0.1 * min(mentions, 4) + 0.1 * min(substantive, 2))
    level = "core" if (mentions >= 2 or substantive >= 1) else "normal"
    return {"level": level, "body_mentions": mentions, "score": round(score, 3),
            "contexts": contexts[:3], "filtered": False}


def _pagerank(G, alpha=0.85, max_iter=100, tol=1e-8):
    """PageRank：优先用 networkx/scipy，缺 scipy 时回退到 numpy 幂迭代。"""
    try:
        return nx.pagerank(G, alpha=alpha)
    except Exception:
        nodes = list(G.nodes())
        n = len(nodes)
        if n == 0:
            return {}
        idx = {node: i for i, node in enumerate(nodes)}
        M = np.zeros((n, n), dtype=float)
        dangling = np.zeros(n, dtype=float)
        for u in nodes:
            out = G.out_degree(u)
            if out == 0:
                dangling[idx[u]] = 1.0
            else:
                for v in G.successors(u):
                    M[idx[v], idx[u]] += 1.0 / out
        p = np.full(n, 1.0 / n)
        for _ in range(max_iter):
            new = alpha * (M @ p + dangling.dot(p) / n) + (1.0 - alpha) / n
            if np.abs(new - p).sum() < tol:
                p = new
                break
            p = new
        return {node: float(p[idx[node]]) for node in nodes}


def build_graph(papers):
    """
    papers: list of {"id","title","references":[{"text":...},...]}
    返回 {nodes, links, cornerstone, derivative}
    """
    G = nx.DiGraph()
    title_map = {}
    for p in papers:
        G.add_node(p["id"], title=p["title"],
                   year=p.get("year", ""), venue=p.get("venue", ""),
                   authors=p.get("authors", ""), arxiv_id=p.get("arxiv_id", ""))
        title_map[p["id"]] = {"title": p["title"], "words": _title_words(p["title"])}

    filtered_cites = []
    for p in papers:
        body = _body_before_refs(p.get("full_text") or "")
        cites_numeric = bool(re.search(r"\[\d+\]", body))
        for r in (p.get("references") or []):
            rt = (r.get("text", "") or "").lower()
            if not rt:
                continue
            for pid2, info in title_map.items():
                if pid2 == p["id"]:
                    continue
                t_words = info["words"]
                if len(t_words) < 3:
                    continue
                hits = sum(1 for w in t_words if w in rt)
                # 阈值取 80% 且至少 3 词：太低会把"某篇论文的参考文献"误判成引用该论文
                # （实测 50% 阈值下 BERT(2018) 被误连到 T5(2019)，时间上不可能）
                need = max(3, int(len(t_words) * 0.8))
                if hits < need:
                    continue
                quality = _citation_quality(body, r, info["title"], cites_numeric)
                if quality.get("filtered"):
                    # 正文从未实际引用（只在参考文献列表出现）→ 应付式引用，不建边
                    filtered_cites.append({
                        "source": p["id"], "target": pid2,
                        "matched_title": info["title"],
                        "reference": (r.get("text") or "")[:200],
                        "quality": quality,
                    })
                    break
                G.add_edge(p["id"], pid2, type="cites",
                           evidence={"matched_title": info["title"],
                                     "hits": hits, "threshold": need,
                                     "quality": quality})
                break

    # 版本关系边：同一篇论文的不同版本之间没有引用关系（不会引自己），
    # 用「同 arXiv ID」或「标题高度相似」连接，避免库里只有多版本时图谱恒为空。
    for i, a in enumerate(papers):
        for b in papers[i + 1:]:
            aid, bid = _arxiv_id(a.get("filename", "")), _arxiv_id(b.get("filename", ""))
            same_arxiv = bool(aid) and aid == bid
            sim = _title_sim(a.get("title", ""), b.get("title", ""))
            if same_arxiv or sim >= VERSION_SIM_MIN:
                # 只连一条（双向会在图上画出两条重叠弧线），语义即“同源版本”
                if not G.has_edge(a["id"], b["id"]) and not G.has_edge(b["id"], a["id"]):
                    ev = {"arxiv_id": aid or "", "similarity": round(sim, 3),
                          "basis": "arxiv_id" if same_arxiv else "title_similarity"}
                    G.add_edge(a["id"], b["id"], type="version", evidence=ev)

    nodes = []
    links = []
    for nid, data in G.nodes(data=True):
        node = {"id": nid, "title": data.get("title", nid)}
        for k in ("year", "venue", "authors", "arxiv_id"):
            if data.get(k):
                node[k] = data[k]
        nodes.append(node)
    for s, t, data in G.edges(data=True):
        ev = data.get("evidence", {})
        links.append({"source": s, "target": t, "type": data.get("type", "cites"),
                      "evidence": ev, "quality": ev.get("quality", {})})

    # 基石论文：PageRank 高
    pr = _pagerank(G, alpha=0.85) if G.number_of_nodes() else {}
    # 中介中心性：看哪篇论文处在引用路径的“咽喉”位置
    bc = nx.betweenness_centrality(G) if G.number_of_nodes() else {}
    # 把影响力写回节点，前端可据此调整节点大小/颜色
    for node in nodes:
        node["pagerank"] = round(pr.get(node["id"], 0), 4)
        node["betweenness"] = round(bc.get(node["id"], 0), 4)
    # 边缘衍生论文：出度大、入度小
    out_deg = dict(G.out_degree())
    in_deg = dict(G.in_degree())
    scored = []
    for nid in nodes:
        scored.append({
            "id": nid["id"], "title": nid["title"],
            "pagerank": round(pr.get(nid["id"], 0), 4),
            "betweenness": round(bc.get(nid["id"], 0), 4),
            "in": in_deg.get(nid["id"], 0), "out": out_deg.get(nid["id"], 0),
        })
    scored.sort(key=lambda x: -x["pagerank"])
    cornerstone = scored[: max(1, len(scored) // 3)] if scored else []
    # 边缘衍生论文：引用别人多(out大) 且 被引少(in小)
    derivative = sorted(scored, key=lambda x: (x["out"], -x["in"]))[: max(1, len(scored) // 3)] if scored else []

    return {
        "nodes": nodes,
        "links": links,
        "cornerstone": cornerstone,
        "derivative": derivative,
        "stats": {
            "n_papers": len(papers),
            "n_links": len(links),
            "n_cites": sum(1 for l in links if l["type"] == "cites"),
            "n_version": sum(1 for l in links if l["type"] == "version"),
            "n_perfunctory": len(filtered_cites),
            "n_core_cites": sum(
                1 for l in links
                if l["type"] == "cites" and (l.get("quality") or {}).get("level") == "core"
            ),
            "density": round(nx.density(G), 3) if G.number_of_nodes() else 0,
        },
        "filtered_cites": filtered_cites,
    }
