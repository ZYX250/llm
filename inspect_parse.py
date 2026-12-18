# -*- coding: utf-8 -*-
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))
import pdf_parser  # noqa: E402

out = {}
for name, rel in (("v7", "6ac088d680/1706.03762v7.pdf"), ("v1", "eb4e4de195/1706.03762v1.pdf")):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend", "papers", rel)
    r = pdf_parser.parse_pdf(path)
    out[name] = {
        "abstract": r["meta"]["abstract"],
        "abstract_len": len(r["meta"]["abstract"]),
        "authors": r["meta"]["authors_list"],
        "arxiv_id": r["meta"]["arxiv_id"],
        "venue": r["meta"]["venue"],
        "year": r["meta"]["year"],
        "headings": r["headings"],
        "figures": r["figures"],
        "table_captions": r["table_captions"],
        "n_tables": len(r["tables"]),
        "table_cols": [max(len(row) for row in t["data"]) for t in r["tables"]],
        "n_images": len(r["images"]),
        "warnings": r["parse_stats"]["warnings"],
        "layout_types": sorted({p["type"] for p in r["layout"]}),
    }

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "baseline", "inspect_parse.json"),
          "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("ok")
