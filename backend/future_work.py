"""
future_work.py — Future Work / Limitations 抽取（P1-2）

离线部分：从 Conclusion / Discussion / Limitations 章节抽取「未来工作」句子，
拆成原子化 idea（一条只含一个可检验主张）。后续「谁解决 / 仍开放」追踪由
P1-4 的 arXiv 追踪池 + embedding 三重判定补齐（需要网络/API，本模块不依赖）。

数据契约：
    extract_future_work(parse) -> list[{
        "idea_id": "idea-1",
        "text": str,
        "source_section": "Conclusion",
        "category": "方法|数据|评测|理论|应用|其他",
        "status": "仍开放",
        "keywords": [...],
        "confidence": 0.8,
    }]
"""
import re

# 未来工作/开放问题的线索词
FUTURE_CUES = (
    "we plan to", "we intend", "future work", "will investigate", "will explore",
    "will study", "will extend", "will apply", "could be extended", "could be applied",
    "could be improved", "we leave", "remains open", "remains future", "remains an open",
    "an interesting direction", "a promising direction", "in future", "in the future",
    "worth investigating", "worth exploring", "open question", "open problem",
    "not addressed", "beyond the scope", "further research",
)

# 章节标题（含变体）
SECTION_TITLES = ("conclusion", "conclusions", "discussion", "limitations",
                  "limitation", "future work", "future directions", "outlook")

# 原子化拆分：长句里若出现「and to investigate / and to apply …」等并列动词，拆开
SPLIT_AND = re.compile(r"\s+and\s+(?=(to\s+)?(investigate|explore|study|extend|apply|improve|analyze|address))\b", re.I)


def _sentence_split(text):
    text = re.sub(r"[ \t]+", " ", text or "")
    parts = re.split(r"(?<=[.!?。！？])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def _section_window(text, section_titles):
    """取第一个匹配章节标题到「下一章标题 / References」之间的文本。"""
    t = re.sub(r"\s+", " ", text or "")
    # 找目标章节标题（在文档中后部，避免命中正文里普通出现的词）
    start = None
    for i, mm in enumerate(re.finditer(r"(?i)\b(%s)\b" % "|".join(section_titles), t)):
        if mm.start() > len(t) * 0.3:
            start = mm.end()
            break
    if start is None:
        return ""
    # 到 References 结束
    m2 = None
    for mm in re.finditer(r"(?i)\breferences\b", t):
        if mm.start() > start:
            m2 = mm
            break
    end = m2.start() if m2 else len(t)
    return t[start:end].strip()


def _keywords(text):
    """名词短语级关键词（best-effort，供后续 embedding 检索）。"""
    words = re.findall(r"[A-Za-z][A-Za-z\-]{2,}", text)
    stop = {"the", "and", "for", "with", "that", "this", "our", "are", "was", "were",
            "been", "has", "have", "had", "not", "but", "from", "into", "over", "such"}
    freq = {}
    for w in words:
        lw = w.lower()
        if lw in stop or len(lw) < 4:
            continue
        freq[lw] = freq.get(lw, 0) + 1
    return sorted(freq, key=freq.get, reverse=True)[:8]


def _category(text):
    t = text.lower()
    if any(k in t for k in ("data", "dataset", "corpus", "benchmark")):
        return "数据"
    if any(k in t for k in ("evaluate", "evaluation", "metric", "bleu", "accuracy", "benchmark")):
        return "评测"
    if any(k in t for k in ("theory", "theoretical", "prove", "proof", "bound")):
        return "理论"
    if any(k in t for k in ("apply", "application", "real-world", "deploy", "extend", "modalities")):
        return "应用"
    if any(k in t for k in ("model", "method", "architecture", "train", "learn", "attention", "network")):
        return "方法"
    return "其他"


def _atomic_ideas(sentences):
    """句子 → 原子 idea：一条只含一个可检验主张（按并列动词拆分）。"""
    ideas = []
    for s in sentences:
        segs = [x.strip() for x in SPLIT_AND.split(s) if x and x.strip()]
        for seg in segs:
            if len(seg) < 12:
                continue
            ideas.append(seg)
    return ideas


def extract_future_work(parse):
    text = parse.get("full_text") or ""
    window = _section_window(text, SECTION_TITLES)
    sentences = _sentence_split(window)
    cues_hit = [s for s in sentences if any(cue in s.lower() for cue in FUTURE_CUES)]
    ideas = _atomic_ideas(cues_hit)
    out = []
    for i, text_ in enumerate(ideas, 1):
        out.append({
            "idea_id": "idea-%d" % i,
            "text": text_,
            "source_section": "Conclusion/Discussion",
            "category": _category(text_),
            "status": "仍开放",
            "keywords": _keywords(text_),
            "confidence": 0.8,
        })
    return out


def scan_library(parses):
    """聚合多篇论文的 Future Work idea（parses: {doc_id: parse}）。"""
    ideas = []
    items = parses.items() if isinstance(parses, dict) else parses
    for doc_id, parse in items:
        title = (parse.get("meta") or {}).get("title", "")
        for idea in extract_future_work(parse):
            ideas.append({**idea, "doc_id": doc_id, "doc_title": title})
    by_cat = {}
    for i in ideas:
        by_cat[i["category"]] = by_cat.get(i["category"], 0) + 1
    return {"ideas": ideas, "stats": {"n_ideas": len(ideas), "by_category": by_cat}}
