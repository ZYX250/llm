"""
diff_engine.py — 论文版本差异（P1-1）

离线可运行，不依赖 LLM/embedding。三层结构：
1. 摘要 diff：meta.abstract 已清洗，句子级 SequenceMatcher（核心信号，如 41.0→41.8）。
2. 正文 diff：Abstract 与 References 之间的正文，句子级 + 数字/符号噪声过滤。
3. 参考文献 diff：结构化列表，按归一化 key 对齐，输出 added / removed（如 36→40）。

后续可升级为「embedding 余弦 + 编辑距离」段落对齐，阈值写入 CONFIG。
"""
import difflib
import re


def _norm(text):
    t = re.sub(r"\s+", " ", text or "").strip()
    # 去除竖向 arXiv 戳 / 学科分类残留，避免污染正文 diff
    t = re.sub(r"(?i)arxiv\s*:?\s*[\d]{4}\.[\d]{4,5}(v\d+)?", " ", t)
    t = re.sub(r"\[[a-z]{2}\.[A-Z]{2,}\]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _sentences(text):
    text = re.sub(r"[ \t]+", " ", text or "")
    parts = re.split(r"(?<=[.!?。！？])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def _is_noise(before, after):
    """数字/符号/极短 token 的纯排版噪声，不当作实质修订。"""
    def mostly_symbols(s):
        return len(re.sub(r"[0-9.\s·×−\-–+,()\[\]]", "", s)) < 4
    return mostly_symbols(before) and mostly_symbols(after) and len(before) < 12 and len(after) < 12


def _sentence_diff(a, b):
    sa, sb = _sentences(a), _sentences(b)
    sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    changes = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        before = " ".join(sa[i1:i2])
        after = " ".join(sb[j1:j2])
        if _is_noise(before, after):
            continue
        changes.append({
            "type": {"replace": "modified", "delete": "removed", "insert": "added"}[tag],
            "before": before,
            "after": after,
        })
    return changes, round(sm.ratio(), 4)


def _ref_key(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())[:80]


def _refs_diff(ra, rb):
    ka = {_ref_key(r.get("text", "")): r for r in ra}
    kb = {_ref_key(r.get("text", "")): r for r in rb}
    added = [r for k, r in kb.items() if k not in ka]
    removed = [r for k, r in ka.items() if k not in kb]
    return added, removed


def _body_between(text):
    """Abstract 之后、References 之前的正文窗口。"""
    t = _norm(text)
    m = re.search(r"(?i)\babstract\b", t)
    start = m.end() if m else 0
    m2 = None
    for mm in re.finditer(r"(?i)\breferences\b", t):
        if mm.start() > len(t) * 0.3:
            m2 = mm
    end = m2.start() if m2 else len(t)
    return t[start:end].strip()


def diff_papers(parse_a, parse_b):
    meta_a, meta_b = parse_a.get("meta", {}), parse_b.get("meta", {})
    ab_changes, ab_sim = _sentence_diff(meta_a.get("abstract", ""), meta_b.get("abstract", ""))

    ta = parse_a.get("full_text") or ""
    tb = parse_b.get("full_text") or ""
    body_a, body_b = _body_between(ta), _body_between(tb)
    body_changes, body_sim = _sentence_diff(body_a, body_b)

    ra = parse_a.get("references", [])
    rb = parse_b.get("references", [])
    refs_added, refs_removed = _refs_diff(ra, rb)

    def count(changes, typ):
        return sum(1 for c in changes if c["type"] == typ)

    stats = {
        "abstract_similarity": ab_sim,
        "body_similarity": body_sim,
        "abstract_changes": len(ab_changes),
        "body_changes": len(body_changes),
        "added": count(body_changes, "added") + count(ab_changes, "added"),
        "removed": count(body_changes, "removed") + count(ab_changes, "removed"),
        "modified": count(body_changes, "modified") + count(ab_changes, "modified"),
        "refs_before": len(ra),
        "refs_after": len(rb),
        "refs_added": len(refs_added),
        "refs_removed": len(refs_removed),
    }
    return {
        "stats": stats,
        "abstract_changes": ab_changes,
        "body_changes": body_changes,
        "refs_added": refs_added,
        "refs_removed": refs_removed,
    }
