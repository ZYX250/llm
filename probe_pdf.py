# -*- coding: utf-8 -*-
"""探查 v1/v7 的书签、首页版面、表格、图片，指导解析重构。"""
import json
import os

import pymupdf

BACKEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
PAPERS = {
    "v1": os.path.join(BACKEND, "papers", "eb4e4de195", "1706.03762v1.pdf"),
    "v7": os.path.join(BACKEND, "papers", "6ac088d680", "1706.03762v7.pdf"),
}

out = {}
for name, path in PAPERS.items():
    doc = pymupdf.open(path)
    toc = doc.get_toc()
    out[name] = {"n_pages": len(doc), "toc": toc[:30], "n_toc": len(toc)}

    # 首页 span 级信息（字号/字体/文本）
    page = doc[0]
    lines = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for l in b.get("lines", []):
            txt = "".join(s.get("text", "") for s in l.get("spans", [])).strip()
            if not txt:
                continue
            sizes = [round(s["size"], 1) for s in l.get("spans", [])]
            fonts = sorted(set(s["font"] for s in l.get("spans", [])))
            lines.append({"y0": round(l["bbox"][1], 1), "size": max(sizes),
                          "text": txt[:80], "fonts": fonts[:4]})
    out[name]["page1_lines"] = lines[:40]

    # 表格与图片统计
    tbl_pages = []
    img_pages = []
    for i in range(len(doc)):
        p = doc[i]
        try:
            tbs = p.find_tables()
        except Exception:
            tbs = []
        for t in tbs:
            try:
                data = t.extract()
            except Exception:
                data = []
            maxc = max(len(r) for r in data) if data else 0
            if maxc > 12:
                tbl_pages.append({"page": i + 1, "cols": maxc, "rows": len(data)})
        n_img = len(p.get_image_info())
        if n_img:
            img_pages.append({"page": i + 1, "n": n_img})
    out[name]["wide_table_pages"] = tbl_pages[:8]
    out[name]["image_pages"] = img_pages[:8]
    doc.close()

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "baseline", "probe_pdf.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("written", os.path.join(os.path.dirname(os.path.abspath(__file__)), "baseline", "probe_pdf.json"))