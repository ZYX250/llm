# -*- coding: utf-8 -*-
"""P-1 基线：解析 v1/v7，输出结构化指标到 baseline/，供后续对比。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "backend")
sys.path.insert(0, BACKEND)

import pdf_parser  # noqa: E402

PAPERS = {
    "v1": os.path.join(BACKEND, "papers", "eb4e4de195", "1706.03762v1.pdf"),
    "v7": os.path.join(BACKEND, "papers", "6ac088d680", "1706.03762v7.pdf"),
}
BOILER = ("provided proper attribution", "reproduce the tables", "scholarly works",
          "arxiv:", "copyright", "licensed under", "all rights reserved", "preprint")


def heading_quality(headings):
    total = len(headings)
    if not total:
        return {"n": 0, "n_level1": 0, "n_level2": 0, "n_level3": 0,
                "n_boilerplate": 0, "has_introduction": False}
    lv = {"1": 0, "2": 0, "3": 0}
    for h in headings:
        lv[str(h.get("level", 0))] = lv.get(str(h.get("level", 0)), 0) + 1
    t = " ".join(h.get("title", "") for h in headings).lower()
    boiler = sum(1 for h in headings if any(b in h.get("title", "").lower() for b in BOILER))
    has_intro = any(h.get("title", "").strip().lower() in ("introduction", "1 introduction", "1")
                    for h in headings)
    return {"n": total, "n_level1": lv.get("1", 0), "n_level2": lv.get("2", 0),
            "n_level3": lv.get("3", 0), "n_boilerplate": boiler,
            "has_introduction": has_intro, "sample": [h.get("title")[:40] for h in headings[:8]]}


def main():
    out = {}
    for name, path in PAPERS.items():
        r = pdf_parser.parse_pdf(path)
        tables = r.get("tables", [])
        col_max = [max(len(row) for row in t.get("data", [])) for t in tables]
        out[name] = {
            "title": r["meta"].get("title"),
            "authors": r["meta"].get("authors"),
            "authors_empty": not (r["meta"].get("authors") or "").strip(),
            "abstract_len": len(r["meta"].get("abstract") or ""),
            "page_count": r.get("page_count"),
            "char_count": r.get("char_count"),
            "used_ocr": r.get("used_ocr"),
            "headings": heading_quality(r.get("headings", [])),
            "n_formulas": len(r.get("formulas", [])),
            "formula_sample": (r.get("formulas") or [])[:3],
            "n_tables": len(tables),
            "table_col_max": col_max[:6],
            "n_references": len(r.get("references", [])),
            "n_chunks": len(r.get("chunks", [])),
            "has_figures": "figures" in r,
        }
    os.makedirs(os.path.join(HERE, "baseline"), exist_ok=True)
    with open(os.path.join(HERE, "baseline", "baseline_parse.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
