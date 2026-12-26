"""
arxiv_engine.py — 论文自动检索、追踪与智能推荐
调用 arXiv API 检索论文；识别摘要中的 GitHub 链接以标记“易复现”；
支持按相关性排序并给出推荐理由。
"""
import re
import time
import xml.etree.ElementTree as ET

import requests

ARXIV_API = "https://export.arxiv.org/api/query"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ResearchAssistant/1.0; +https://github.com/ZYX250/llm)"}
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


def _clean(tag):
    return re.sub(r"\{[^}]*\}", "", tag)


def _normalize_query(q):
    """arXiv 接口必须带字段前缀：裸词查询（如 Large Language Model）会让服务端长时间不返回。"""
    q = (q or "").strip()
    if not q:
        return 'all:""'
    if re.match(r"^(all|ti|au|abs|cat|co|jr|rn|id)\s*:", q, re.I):
        return q
    q = q.replace('"', "")
    return 'all:"%s"' % q


# Future Work 关键词里的泛动词/虚词不参与检索，避免把整段 idea 当作精确短语。
IDEA_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "our", "are", "was", "were",
    "has", "have", "had", "not", "but", "from", "into", "over", "such", "will",
    "involving", "involved", "include", "includes", "including",
    "can", "may", "also", "more", "paper", "work", "future", "investigate",
    "explore", "study", "extend", "apply", "improve", "propose", "could",
    "should", "would", "using", "used", "based", "plan", "plans", "intend",
    "intends", "make", "making", "problem", "problems", "approach", "approaches",
    "method", "methods", "result", "results", "however", "therefore", "toward",
    "towards", "via", "within", "without", "between", "through", "under",
    "further", "potential", "possible", "direction", "directions", "open",
    "question", "questions", "available", "soon", "provide", "provides",
    "aim", "aims", "address", "addresses", "handle", "handling", "efficiently",
    "efficient", "large", "small", "input", "output", "inputs", "outputs",
    "different", "various", "several", "particularly", "especially", "well",
    "new", "novel", "state", "art", "might", "many", "much", "use", "uses",
    "need", "needs", "time", "real", "world", "general", "often", "enable",
    "enables", "allow", "allows", "help", "helps",
}


def _idea_terms(value, max_terms):
    """从关键词列表或自由文本中提取检索词（小写、去停用词、去重）。"""
    if isinstance(value, (list, tuple)):
        text = " ".join(str(x) for x in value)
    else:
        text = str(value or "")
    words = re.findall(r"[a-z][a-z0-9\-]{2,}", text.lower())
    out = []
    for w in words:
        if w in IDEA_STOPWORDS or len(w) < 3:
            continue
        if w not in out:
            out.append(w)
        if len(out) >= max_terms:
            break
    return out


def idea_query(keywords=None, text="", max_terms=4, mode="and"):
    """把 Future Work 关键词转成 arXiv 布尔查询。

    - 优先用 keywords（future_work 按词频提取），为空/全被过滤时退回 text；
    - 多个词用 AND 组合，mode="or" 时用 OR（用于 0 结果兜底）；
    - 返回带 all: 字段前缀的查询串，_normalize_query 不再把它包成整句精确短语。
    """
    terms = _idea_terms(keywords or [], max_terms)
    if not terms:
        terms = _idea_terms(text, max_terms)
    if not terms:
        return str(text or "").strip()[:220]
    joiner = " OR " if str(mode).lower() == "or" else " AND "
    return joiner.join('all:"%s"' % t for t in terms)


_CACHE = {}
_CACHE_TTL = 600  # 10 分钟内同一查询直接复用，避免重复等待


def search(query, max_results=10, sort_by="relevance"):
    """检索 arXiv，同参数 10 分钟内直接复用结果。

    缓存只放在进程内；`sort_by` 默认 relevance（与我的主题最接近），
    定时追踪 / 旧 idea 校验时传 submittedDate 取最新论文。
    缓存 key 包含 sort_by，避免两种排序互相污染。
    """
    key = ((query or "").strip().lower(), max_results, sort_by)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < _CACHE_TTL:
        return hit[1]
    params = {
        "search_query": _normalize_query(query),
        "start": 0,
        "max_results": max_results,
        "sortBy": sort_by if sort_by in ("relevance", "lastUpdatedDate", "submittedDate") else "relevance",
    }
    root = None
    last_err = None
    # arXiv 在部分网络下会长时间挂起：限制连接/读取超时并重试一次
    for attempt in range(2):
        try:
            r = requests.get(ARXIV_API, params=params, headers=HEADERS, timeout=(10, 30))
            r.raise_for_status()
            root = ET.fromstring(r.content)
            break
        except Exception as e:
            last_err = e
            if attempt == 0:
                time.sleep(1)
    if root is None:
        raise RuntimeError(f"arXiv 接口无响应（{type(last_err).__name__}）：请检查网络或稍后重试")
    items = _parse_entries(root)
    _CACHE[key] = (time.time(), items)
    return items


def _parse_entries(root):
    """把 arXiv Atom 响应转成统一条目结构。"""
    items = []
    for entry in root.findall("atom:entry", NS):
        title = re.sub(r"\s+", " ", entry.findtext("atom:title", "", NS)).strip()
        summary = re.sub(r"\s+", " ", entry.findtext("atom:summary", "", NS)).strip()
        authors = [a.findtext("atom:name", "", NS) for a in entry.findall("atom:author", NS)]
        link = entry.findtext("atom:id", "", NS)
        pub = entry.findtext("atom:published", "", NS)
        github = re.search(r"(https?://(?:github\.com|gitlab\.com|huggingface\.co)[^\s>]+)", summary)
        items.append({
            "title": title,
            "authors": authors[:8],
            "abstract": summary,
            "url": link.replace("http://", "https://"),
            # atom:id 返回的是 http:// 明文地址，统一升到 https 再给浏览器。
            "pdf": link.replace("/abs/", "/pdf/").replace("http://", "https://") + ".pdf",
            "published": pub,
            "github": github.group(1) if github else None,
            "reproducible": bool(github),
        })
    return items


def search_by_id(arxiv_id, timeout=(10, 30)):
    """按 arXiv 编号取元数据（自动入库前确认标题/链接）。查不到返回 None。"""
    key = ("id", (arxiv_id or "").strip().lower())
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < _CACHE_TTL:
        return hit[1]
    try:
        r = requests.get(
            ARXIV_API,
            params={"id_list": arxiv_id, "max_results": 1},
            headers=HEADERS, timeout=timeout,
        )
        r.raise_for_status()
        root = ET.fromstring(r.content)
        items = _parse_entries(root)
        out = items[0] if items else None
        _CACHE[key] = (time.time(), out)
        return out
    except Exception:
        return None


def recommend(items, local_titles):
    """根据与本地文献库的相关性给推荐理由，优先带 GitHub 代码。"""
    local_words = []
    for t in local_titles:
        local_words += re.findall(r"[a-z][a-z0-9_\-]{2,}", t.lower())
    from collections import Counter
    lw = Counter(local_words)
    out = []
    for it in items:
        words = set(re.findall(r"[a-z][a-z0-9_\-]{2,}", it["title"].lower()))
        overlap = sum(lw[w] for w in words if lw[w] > 0)
        reason = "与本地文献主题相关" if overlap >= 2 else "主题匹配度一般"
        if it.get("github"):
            reason += "；附带开源代码，易复现"
        out.append({**it, "reason": reason})
    return out


# PDF 下载走两个域名：主站实测 1~2 秒，镜像站作为回退（部分网络下主站会挂起）。
PDF_BASES = ("https://arxiv.org/pdf/", "https://export.arxiv.org/pdf/")


def fetch_pdf(arxiv_id, timeout=(8, 25)):
    """按 arXiv 编号下载 PDF 字节流，返回 (content, 命中的域名)。

    交给后端代理而不是让浏览器直连：浏览器一旦落到裸 http 或海外冷连接就会超时，
    后端可以限制超时、换镜像、把失败原因带回前端。
    """
    errs = []
    for base in PDF_BASES:
        try:
            r = requests.get(base + arxiv_id + ".pdf", headers=HEADERS,
                             timeout=timeout, stream=True)
            ctype = (r.headers.get("Content-Type") or "").lower()
            if r.status_code == 200 and "pdf" in ctype:
                return r.content, base
            errs.append(f"{base} HTTP {r.status_code}")
        except Exception as e:
            errs.append(f"{base} {type(e).__name__}")
    raise RuntimeError("；".join(errs) or "未知错误")
