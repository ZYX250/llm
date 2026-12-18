# -*- coding: utf-8 -*-
"""探查 v1↔v7 diff：摘要信号 + 参考文献增删 + 正文变化。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "backend"))

import pdf_parser
import diff_engine

p1 = pdf_parser.parse_pdf(os.path.join(HERE, "backend", "papers", "eb4e4de195", "1706.03762v1.pdf"))
p7 = pdf_parser.parse_pdf(os.path.join(HERE, "backend", "papers", "6ac088d680", "1706.03762v7.pdf"))
d = diff_engine.diff_papers(p1, p7)
out = {
    "stats": d["stats"],
    "abstract_changes": d["abstract_changes"],
    "body_changes_sample": d["body_changes"][:12],
    "refs_added": [r["text"][:60] for r in d["refs_added"]],
    "refs_removed": [r["text"][:60] for r in d["refs_removed"]],
}
with open(os.path.join(HERE, "baseline", "probe_diff.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("stats:", json.dumps(d["stats"], ensure_ascii=False))
