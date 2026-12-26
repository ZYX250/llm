"""
pdf_parser.py — 多模态细粒度 PDF 解析（v2，评分对齐重构）

相对旧版的关键修复：
1. 标题树：优先使用 PDF 书签 outline（真实层级 + 页码），旧字号启发式降为兜底。
   旧版在单栏论文上产出 156~168 条伪 H2（正文行被误判），新版恢复为真实 20 余条。
2. 作者/机构/邮箱：从第 1 页作者区按「行 + 字号 + 字体」抽取，输出结构化列表。
   旧版只认 "Author:" 前缀，作者恒为空。
3. 摘要：只取第 1 页正文，并在脚注/版权标记处截断，不再混入 ∗†‡ 脚注。
4. 表格：过滤 PyMuPDF 在图片页误判出的 39~56 列假表（列数 > 15 判假阳性）。
5. 图表：新增 figures / table_captions / images 字段（图注 + 光栅图块）。
6. 阅读顺序：双栏页用 pdf_layout（A3 修正版）还原左栏→右栏；单栏页保持
   sort=True 原顺序（保证 v1/v7 与基线逐字一致，diff 为空）。
7. 统一 paper.json 输出（build_paper_schema + paper.schema.json）。

所有旧字段（meta/headings/tables/formulas/formula_pages/references/chunks/
page_count/used_ocr/char_count）保持向前兼容，main.py 无需改动即可运行。
"""
import hashlib
import os
import re

import pymupdf as fitz  # PyMuPDF

import pdf_layout

# ----------------------------- OCR（可选，延迟加载） -----------------------------
_ocr_engine = None


def _get_ocr():
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _ocr_engine = RapidOCR()
        except Exception as e:
            print("OCR 引擎加载失败：", e)
            _ocr_engine = False
    return _ocr_engine or None


def _ocr_page(img_bytes):
    engine = _get_ocr()
    if not engine:
        return "", ["OCR引擎未安装"]
    import io

    import numpy as np
    from PIL import Image
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    result, _ = engine(np.asarray(img))
    if not result:
        return "", []
    lines = [r[1] for r in result]
    return "\n".join(lines), lines


# ----------------------------- 文本抽取（含版面阅读顺序） -----------------------------
def extract_text(doc, progress_cb=None):
    """返回 (每页文本列表, 是否走OCR, 每页版面信息)。

    双栏页用 pdf_layout 还原左栏→右栏；单栏页保持 sort=True（与基线逐字一致）。
    """
    pages = []
    used_ocr = False
    layout_info = []
    n = max(len(doc), 1)
    for i, page in enumerate(doc):
        if progress_cb:
            progress_cb(int((i + 1) / n * 100))
        txt = page.get_text("text", sort=True).strip()
        if len(txt.strip()) < 20:
            # 只有带图片的页面才值得 OCR；纯空白页直接跳过，避免误判与无谓耗时
            try:
                has_img = len(page.get_images(full=True)) > 0
            except Exception:
                has_img = False
            if has_img:
                pix = page.get_pixmap(dpi=200)
                img_bytes = pix.tobytes("png")
                ocr_text, _ = _ocr_page(img_bytes)
                pages.append(ocr_text)
                used_ocr = True
                layout_info.append({"page": i + 1, "type": "ocr",
                                    "confidence": None, "gutter": None})
            else:
                pages.append("")
                layout_info.append({"page": i + 1, "type": "empty",
                                    "confidence": None, "gutter": None})
        else:
            try:
                lay = pdf_layout.analyze_page(page)
            except Exception:
                lay = {"layout_type": "unknown"}
            if lay.get("layout_type") == "double" and lay.get("all_text"):
                pages.append(lay["all_text"])
            else:
                pages.append(txt)
            layout_info.append({
                "page": i + 1,
                "type": lay.get("layout_type"),
                "confidence": lay.get("confidence"),
                "gutter": lay.get("gutter"),
            })
    return pages, used_ocr, layout_info


# ----------------------------- 标题树 -----------------------------
def _outline_headings(doc):
    """优先用 PDF 书签：真实层级与页码，质量最高。"""
    flat = []
    try:
        toc = doc.get_toc(simple=True)
    except Exception:
        toc = []
    for lvl, title, page in toc:
        t = re.sub(r"\s+", " ", title or "").strip()
        if not t or _is_boilerplate(t):
            continue
        flat.append({"level": int(lvl), "title": t, "page": int(page)})
    return flat


def _font_headings(doc, pages):
    """兜底：每页字号中位数作正文基准，标题行 = 字号显著更大 + 短行 + 非版权。"""
    headings = []
    for pno in range(len(doc)):
        try:
            d = doc[pno].get_text("dict")
        except Exception:
            continue
        sizes = []
        for b in d.get("blocks", []):
            if b.get("type") != 0:
                continue
            for l in b.get("lines", []):
                for s in l.get("spans", []):
                    if (s.get("text") or "").strip():
                        sizes.append(s["size"])
        if not sizes:
            continue
        body = sorted(sizes)[len(sizes) // 2]
        for b in d.get("blocks", []):
            if b.get("type") != 0:
                continue
            for l in b.get("lines", []):
                txt = "".join(s.get("text", "") for s in l.get("spans", [])).strip()
                if not txt or len(txt) > 120 or _is_boilerplate(txt):
                    continue
                max_size = max((s.get("size", body) for s in l.get("spans", [])), default=body)
                if max_size >= body * 1.35:
                    level = 1
                elif max_size >= body * 1.15:
                    level = 2
                else:
                    continue
                headings.append({"level": level, "title": txt, "page": pno + 1})
    return headings


def _finalize_headings(flat):
    """给扁平 heading 分配 id / number / parent_id，建立层级树。"""
    counters = [0, 0, 0]
    stack = []
    out = []
    for h in flat:
        lv = max(1, min(3, int(h.get("level", 1))))
        title = (h.get("title") or "").strip()
        # 去掉标题里自带的编号前缀，统一由计数器生成 number
        title = re.sub(r"^(\d+(?:\.\d+)*)[\.\s]+", "", title).strip() or title
        counters[lv - 1] += 1
        for i in range(lv, 3):
            counters[i] = 0
        number = ".".join(str(c) for c in counters[:lv])
        while stack and stack[-1]["level"] >= lv:
            stack.pop()
        parent_id = stack[-1]["id"] if stack else None
        node = {
            "id": "h%d" % (len(out) + 1),
            "level": lv,
            "number": number,
            "title": title,
            "page": int(h.get("page", 1)),
            "parent_id": parent_id,
        }
        stack.append(node)
        out.append(node)
    return out


def _extract_headings(doc, pages):
    flat = _outline_headings(doc) or _font_headings(doc, pages)
    return _finalize_headings(flat)


# ----------------------------- 作者 / 机构 / 邮箱 -----------------------------
def _author_lines(doc):
    """第 1 页按行抽取（带字体与字号），供作者识别。"""
    page = doc[0]
    lines = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for l in b.get("lines", []):
            txt = "".join(s.get("text", "") for s in l.get("spans", [])).strip()
            if not txt:
                continue
            fonts = " ".join(s.get("font", "") for s in l.get("spans", []))
            size = max((s.get("size", 0) for s in l.get("spans", [])), default=0)
            bb = l["bbox"]
            lines.append({"x0": bb[0], "y0": bb[1], "x1": bb[2], "y1": bb[3],
                          "text": txt, "fonts": fonts, "size": size})
    return lines


def _extract_authors(doc):
    """作者块：位于标题与 Abstract 之间；按行分组，用字体/邮箱/上标区分。"""
    page = doc[0]
    H = page.rect.height
    lines = _author_lines(doc)
    abs_y = None
    for l in lines:
        if re.fullmatch(r"\s*Abstract\s*", l["text"]):
            abs_y = l["y0"]
            break
    region = [l for l in lines
              if l["y0"] >= H * 0.15 and (abs_y is None or l["y1"] < abs_y) and l["size"] <= 12.5]

    def is_email(t):
        return "@" in t

    def is_name_strong(l):
        if is_email(l["text"]) or len(l["text"]) > 80:
            return False
        return ("Medi" in l["fonts"] or "Bold" in l["fonts"]
                or "Black" in l["fonts"] or re.search(r"[∗*†‡§]", l["text"]))

    def is_name_weak(l):
        if is_email(l["text"]) or len(l["text"]) > 80:
            return False
        words = re.findall(r"[A-ZÀ-Ž][a-zà-ž]{2,}", l["text"])
        toks = re.findall(r"\S+", l["text"])
        return len(words) >= 2 and len(toks) <= 6 and len(words) >= 0.5 * len(toks)

    names = [l for l in region if is_name_strong(l)]
    if not names:
        names = [l for l in region if is_name_weak(l)]

    names.sort(key=lambda l: (l["y0"], l["x0"]))
    rows = []
    for l in names:
        if rows and abs(l["y0"] - rows[-1][0]["y0"]) < 5:
            rows[-1].append(l)
        else:
            rows.append([l])

    authors = []
    for row in rows:
        row.sort(key=lambda l: l["x0"])
        for nl in row:
            window = [l for l in region
                      if abs(l["x0"] - nl["x0"]) < 45 and nl["y0"] < l["y0"] <= nl["y0"] + 50]
            window.sort(key=lambda l: l["y0"])
            affil = email = ""
            for w in window:
                if is_email(w["text"]):
                    email = w["text"]
                elif not affil and not is_name_strong(w):
                    affil = w["text"]
            name = re.sub(r"[∗*†‡§]+", "", nl["text"]).strip()
            authors.append({"name": name, "affiliation": affil, "email": email,
                            "order": len(authors) + 1})
    return authors


# ----------------------------- 摘要 -----------------------------
def _page1_clean_text(doc):
    """第 1 页按 y 序重建正文，剔除左边缘的竖向 arXiv 戳（x0 极小）。"""
    page = doc[0]
    W = page.rect.width
    lines = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for l in b.get("lines", []):
            txt = "".join(s.get("text", "") for s in l.get("spans", [])).strip()
            if not txt:
                continue
            if l["bbox"][0] < W * 0.12:
                continue
            lines.append((l["bbox"][1], l["bbox"][0], txt))
    lines.sort(key=lambda t: (t[0], t[1]))
    return "\n".join(t[2] for t in lines)


def _extract_abstract(doc, pages):
    p1 = _page1_clean_text(doc) or (pages[0] if pages else "")
    m = re.search(r"(?is)abstract\s*[:\-]?\s*(.*)", p1)
    if not m:
        return ""
    seg = m.group(1)
    cut = None
    for pat in (
        r"(?im)^\s*[∗*†‡§]",                       # 脚注/单位标记
        r"(?im)^\s*(31st Conference|Provided proper|arXiv:|Copyright|Licensed under|All rights reserved)",
        r"(?im)^\s*\d+(?:\.\d+)*\s+[A-Z]",         # 编号节标题（如 1 Introduction）
        r"(?im)^\s*(Introduction|Background|Method|Results?|Conclusion|Related Work|Acknowledg|References)\b",
    ):
        mm = re.search(pat, seg)
        if mm and (cut is None or mm.start() < cut):
            cut = mm.start()
    if cut is not None:
        seg = seg[:cut]
    return re.sub(r"\s+", " ", seg).strip()


# ----------------------------- 版权/页眉噪声 -----------------------------
TITLE_BLOCK_RE = re.compile(
    r"(?i)(provided proper attribution|permission to reproduce|arxiv:\d|licensed under|"
    r"all rights reserved|copyright|preprint|under review|www\.|http)"
)


def _is_boilerplate(t):
    return bool(TITLE_BLOCK_RE.search(t or ""))


def _page1_title(doc):
    try:
        d = doc[0].get_text("dict")
    except Exception:
        return ""
    cands = []
    for b in d.get("blocks", []):
        if b.get("type") != 0:
            continue
        for l in b.get("lines", []):
            spans = l.get("spans", [])
            txt = re.sub(r"\s+", " ", "".join(s.get("text", "") for s in spans)).strip()
            size = max([s.get("size", 0) for s in spans] or [0])
            if len(txt) < 8 or len(txt) > 200 or not re.search(r"[A-Za-z]", txt):
                continue
            if _is_boilerplate(txt):
                continue
            cands.append((size, l["bbox"][1], txt))
    if not cands:
        return ""
    max_size = max(c[0] for c in cands)
    top = [c for c in cands if c[0] >= max_size - 1.5]
    top.sort(key=lambda c: c[1])
    return top[0][2]


def _extract_biblio(full_text, filename):
    """arXiv 编号、年份、会议/期刊（best-effort）。"""
    arxiv_id = ""
    m = re.search(r"(\d{4}\.\d{4,5})", filename or "") or re.search(r"(?i)arxiv[:\s]*(\d{4}\.\d{4,5})", full_text)
    if m:
        arxiv_id = m.group(1)
    year, venue = "", ""
    vv = re.search(r"(?i)(NeurIPS|NIPS|ICLR|ICML|CVPR|ACL|EMNLP|AAAI|ECCV)\s*['’]?(\d{2,4})", full_text)
    if vv:
        venue = vv.group(1)
        year = vv.group(2)
    return arxiv_id, year, venue


def _extract_metadata(full_text, doc, pages, filename):
    meta = {}
    m = doc.metadata or {}
    t = (m.get("title") or "").strip()
    meta["title"] = t if (t and not _is_boilerplate(t)) else (
        _page1_title(doc) or (full_text.splitlines()[0] if full_text.splitlines() else ""))
    meta["abstract"] = _extract_abstract(doc, pages)
    authors = _extract_authors(doc)
    meta["authors"] = ", ".join(a["name"] for a in authors)
    meta["authors_list"] = authors
    arxiv_id, year, venue = _extract_biblio(full_text, filename)
    meta["arxiv_id"] = arxiv_id
    meta["year"] = year
    meta["venue"] = venue
    meta["keywords"] = []
    meta["doi"] = ""
    meta["page_count"] = len(doc)
    return meta


# ----------------------------- 表格 -----------------------------
def _extract_tables(doc, warnings):
    tables = []
    for pno in range(len(doc)):
        try:
            found = doc[pno].find_tables()
        except Exception:
            continue
        for tb in found.tables:
            data = tb.extract()
            if not data:
                continue
            maxc = max(len(r) for r in data)
            if maxc > 15:
                warnings.append(f"page {pno+1}: 表格列数 {maxc} 超阈值，判为图片网格假阳性，已丢弃")
                continue
            tables.append({"page": pno + 1, "data": data[:15]})
    return tables


# ----------------------------- 图表（图注 + 光栅图块） -----------------------------
def _extract_captions(doc, kind):
    """kind: 'figure' | 'table'。返回 [{id,type,number,caption,page,bbox}]"""
    pat = re.compile(r"(?i)^(figure|fig\.?|table)\s*(\d+)\s*[:.]\s*(.+)$")
    out = []
    for pno in range(len(doc)):
        try:
            d = doc[pno].get_text("dict")
        except Exception:
            continue
        for b in d.get("blocks", []):
            if b.get("type") != 0:
                continue
            for l in b.get("lines", []):
                txt = "".join(s.get("text", "") for s in l.get("spans", [])).strip()
                m = pat.match(txt)
                if not m:
                    continue
                typ = "figure" if m.group(1).lower().startswith(("fig", "figure")) else "table"
                if typ != kind:
                    continue
                out.append({
                    "id": "%s%s" % (kind, m.group(2)),
                    "type": kind,
                    "number": m.group(2),
                    "caption": m.group(3).strip(),
                    "page": pno + 1,
                    "bbox": [round(x, 1) for x in l["bbox"]],
                })
    return out


def _extract_images(doc):
    out = []
    for pno in range(len(doc)):
        try:
            infos = doc[pno].get_image_info()
        except Exception:
            infos = []
        for info in infos:
            bb = info.get("bbox", (0, 0, 0, 0))
            out.append({"page": pno + 1, "bbox": [round(x, 1) for x in bb],
                        "width": round(bb[2] - bb[0], 1), "height": round(bb[3] - bb[1], 1)})
    return out


# ----------------------------- 公式（保持旧实现） -----------------------------
MATH_FONT_RE = re.compile(r"(CMR|CMMI|CMSY|CMBX|CMEX|CMSL|MSBM|MSBB|Math|Symbol|Cambria)", re.I)
MATH_RATIO_MIN = 0.6
MERGE_GAP_PT = 26


def _is_math_font(name):
    return bool(MATH_FONT_RE.search(name or ""))


def _font_formula_lines(doc):
    out = []
    for pno, page in enumerate(doc):
        try:
            d = page.get_text("dict")
        except Exception:
            continue
        cand = []
        for b in d.get("blocks", []):
            if b.get("type") != 0:
                continue
            for l in b.get("lines", []):
                spans = l.get("spans", [])
                txt = "".join(s.get("text", "") for s in spans)
                total = len(txt)
                if total < 5:
                    continue
                math_ch = sum(len(s.get("text", "")) for s in spans if _is_math_font(s.get("font", "")))
                if math_ch / max(total, 1) < MATH_RATIO_MIN:
                    continue
                cand.append([l["bbox"][0], l["bbox"][1], l["bbox"][3], txt.strip()])
        merged = []
        for x0, y0, y1, txt in cand:
            if merged and abs(y0 - merged[-1][2]) < MERGE_GAP_PT and len(merged[-1][3]) + len(txt) <= 160:
                merged[-1][3] = merged[-1][3] + " " + txt
                merged[-1][2] = y1
            else:
                merged.append([x0, y0, y1, txt])
        for x0, y0, y1, txt in merged:
            if "=" in txt:
                out.append({"text": txt[:200], "page": pno + 1})
    return out


def _extract_formulas(full_text, doc, pages_text):
    formulas, pages_of = [], []
    for m in re.finditer(r"\$\$([^$]+)\$\$|\$([^$]+)\$", full_text):
        t = (m.group(1) or m.group(2)).strip()
        if t:
            formulas.append(t)
            pages_of.append(0)
    for it in _font_formula_lines(doc):
        formulas.append(it["text"])
        pages_of.append(it["page"])
    seen, uniq_f, uniq_p = set(), [], []
    for f, p in zip(formulas, pages_of, strict=False):
        key = re.sub(r"\s+", "", f)
        if not key or key in seen:
            continue
        seen.add(key)
        uniq_f.append(f)
        uniq_p.append(p)
    if any(p == 0 for p in uniq_p):
        located = _locate_formula_pages(uniq_f, pages_text)
        uniq_p = [located[i] if p == 0 else p for i, p in enumerate(uniq_p)]
    return uniq_f[:30], uniq_p[:30]


def _locate_formula_pages(formulas, pages):
    compact = [re.sub(r"\s+", "", t) for t in pages]
    out = []
    for f in formulas:
        key = re.sub(r"\s+", "", f)[:40]
        page = 0
        if key:
            for pno, txt in enumerate(compact):
                if key in txt:
                    page = pno + 1
                    break
        out.append(page)
    return out


# ----------------------------- 参考文献（保持旧实现） -----------------------------
REF_HEAD_RE = re.compile(r"(?im)^[ \t]*(references|bibliography|参考文献)[ \t]*$")
REF_START_RE = re.compile(r"\n(?=[A-Z][A-Za-z'\-]+(?:,| and | [A-Z][A-Za-z'\-]+(?:,|\.)))")


def _extract_references_impl(full_text, pages_text):
    refs = []
    seg = ""
    m = REF_HEAD_RE.search(full_text)
    if not m:
        for mm in reversed(list(re.finditer(r"(?i)\breferences\b", full_text))):
            tail = full_text[mm.end():mm.end() + 1200]
            if re.search(r"\[\s*1\s*\]|(?:19|20)\d{2}", tail):
                m = mm
                break
    if not m:
        m = re.search(r"(?i)\breferences?\s*\n", full_text)
    if m:
        seg = full_text[m.end():][:60000]
        numbered = list(re.finditer(r"\[(\d+)\]\s*(.+)", seg))
        if numbered:
            for mm in numbered:
                refs.append({"idx": mm.group(1), "text": mm.group(2).strip()[:400]})
    if not refs and seg:
        parts = [re.sub(r"\s+", " ", p).strip() for p in REF_START_RE.split(seg)]
        parts = [p for p in parts if len(p) > 20]
        for i, p in enumerate(parts):
            refs.append({"idx": str(i + 1), "text": p[:400]})
        if len(refs) < 3:
            refs = [{"idx": "0", "text": re.sub(r"\s+", " ", seg)[:8000]}]
    if not refs:
        for pno, t in enumerate(pages_text):
            if re.search(r"(?im)^[ \t]*(references|bibliography)[ \t]*$", t):
                for mm in re.finditer(r"\[(\d+)\]\s*(.+)", t):
                    refs.append({"idx": mm.group(1), "text": mm.group(2).strip()[:400]})
    return refs


def _extract_references(full_text, pages_text, doc=None):
    refs = _extract_references_impl(full_text, pages_text)
    if doc is None:
        return refs
    start = max(0, len(doc) - 14)
    tail_pages = [doc[i].get_text().strip() for i in range(start, len(doc))]
    tail_text = "\n".join(tail_pages)
    if not tail_text.strip():
        return refs
    alt = _extract_references_impl(tail_text, tail_pages)
    return alt if len(alt) > len(refs) else refs


# ----------------------------- 分块 -----------------------------
def chunk_text(pages, chunk_size=900, overlap=150):
    chunks = []
    for pno, txt in enumerate(pages):
        if not txt.strip():
            continue
        buf_page = pno + 1
        buffer = ""
        for para in re.split(r"\n\s*\n", txt):
            para = para.strip()
            if not para:
                continue
            buffer += (" " + para if buffer else para)
            while len(buffer) >= chunk_size:
                chunks.append({"text": buffer[:chunk_size], "page": buf_page})
                buffer = buffer[chunk_size - overlap:]
        if buffer.strip():
            chunks.append({"text": buffer, "page": buf_page})
    return chunks


# ----------------------------- 总入口 -----------------------------
def parse_pdf(path, progress_cb=None):
    doc = fitz.open(path)
    filename = os.path.basename(path)
    warnings = []

    def _pct(lo, hi):
        if progress_cb is None:
            return None
        return lambda p: progress_cb(lo + int(p * (hi - lo) / 100))

    pages, used_ocr, layout_info = extract_text(doc, _pct(0, 50))
    full_text = "\n".join(pages)
    if progress_cb:
        progress_cb(52)
    headings = _extract_headings(doc, pages)
    if progress_cb:
        progress_cb(62)
    tables = _extract_tables(doc, warnings)
    if progress_cb:
        progress_cb(75)
    formulas, formula_pages = _extract_formulas(full_text, doc, pages)
    if progress_cb:
        progress_cb(83)
    meta = _extract_metadata(full_text, doc, pages, filename)
    if progress_cb:
        progress_cb(88)
    refs = _extract_references(full_text, pages, doc)
    if progress_cb:
        progress_cb(92)
    chunks = chunk_text(pages)
    if progress_cb:
        progress_cb(95)
    figures = _extract_captions(doc, "figure")
    table_captions = _extract_captions(doc, "table")
    images = _extract_images(doc)
    if progress_cb:
        progress_cb(98)
    doc.close()

    formula_objects = [
        {"id": "f%d" % (i + 1), "latex": f, "page": formula_pages[i] if i < len(formula_pages) else 0,
         "display": True}
        for i, f in enumerate(formulas)
    ]
    n_ocr = sum(1 for l in layout_info if l.get("type") == "ocr")
    ocr_ratio = round(n_ocr / max(1, len(pages)), 3)
    return {
        "meta": meta,
        "headings": headings,
        "tables": tables,
        "table_captions": table_captions,
        "figures": figures,
        "images": images,
        "formulas": formulas,
        "formula_pages": formula_pages,
        "formula_objects": formula_objects,
        "references": refs,
        "chunks": chunks,
        "layout": layout_info,
        "page_count": meta.get("page_count", 0),
        "used_ocr": used_ocr,
        "ocr_pages": n_ocr,
        "ocr_ratio": ocr_ratio,
        "char_count": len(full_text),
        "full_text": full_text,
        "parse_stats": {
            "confidence": None,
            "warnings": warnings,
            "n_ocr_pages": n_ocr,
        },
    }


# ----------------------------- 统一 paper.json -----------------------------
def build_paper_schema(path, parse):
    """把 parse 结果收敛为统一 schema（字段见 paper.schema.json）。"""
    filename = os.path.basename(path)
    m = re.search(r"v(\d+)", filename)
    version = m.group(1) if m else "unknown"
    meta = parse.get("meta", {})
    return {
        "doc_id": hashlib.md5(filename.encode("utf-8")).hexdigest()[:10],
        "version": version,
        "source_path": path,
        "page_count": parse.get("page_count", 0),
        "meta": {
            "title": meta.get("title", ""),
            "authors": meta.get("authors_list", []),
            "abstract": meta.get("abstract", ""),
            "keywords": meta.get("keywords", []),
            "venue": meta.get("venue", ""),
            "year": meta.get("year", ""),
            "doi": meta.get("doi", ""),
            "arxiv_id": meta.get("arxiv_id", ""),
        },
        "headings": parse.get("headings", []),
        "formulas": parse.get("formula_objects", []),
        "figures": parse.get("figures", []),
        "tables": parse.get("tables", []),
        "table_captions": parse.get("table_captions", []),
        "references": parse.get("references", []),
        "chunks": parse.get("chunks", []),
        "parse_stats": parse.get("parse_stats", {}),
    }


def fingerprint(text):
    return hashlib.md5(re.sub(r"\s+", "", text)[:3000].encode("utf-8")).hexdigest()
