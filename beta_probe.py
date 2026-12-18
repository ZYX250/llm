# -*- coding: utf-8 -*-
import json
import os
import sys

BACKEND = r"C:\Users\33072\Documents\deepseek-harness\default-workspace\llm_competition\backend"
sys.path.insert(0, BACKEND)
import pdf_parser  # noqa: E402
from vectorstore import VectorStore, _tokenize  # noqa: E402

p = pdf_parser.parse_pdf(os.path.join(BACKEND, "papers", "6ac088d680", "1706.03762v7.pdf"))
out = []
out.append("TOKENS beta query: " + repr(_tokenize("这篇论文的β_1/β_2超参数是多少？")))
for c in p["chunks"]:
    if "β" in c["text"] or "0.98" in c["text"] or "Adam optimizer" in c["text"]:
        out.append("CHUNK p%s: %s" % (c["page"], c["text"][:300].replace("\n", " ")))
vs = VectorStore()
vs.add_paper("v7", "Attention Is All You Need", p["chunks"])
for q in ["这篇论文的β_1/β_2超参数是多少？", "β1 β2 optimizer hyperparameters", "训练用了什么GPU、多少块？"]:
    out.append("=== Q: " + q)
    for h in vs.search(q, top_k=5):
        out.append("  p%s %.3f %s" % (h["page"], h["score"], h["text"][:100].replace("\n", " ")))
open("beta_probe.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
