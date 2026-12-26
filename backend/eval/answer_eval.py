"""回答级对照实验：普通 RAG / Guard Prompt / Guard+程序化+语义校验。

- 12 个 QA 题（eval/qa_set.json）共用同一组检索片段，分别生成三种条件的回答；
- 条件 A：普通 RAG（只要求 [n] 标注，无 GUARD_PROMPT 的 8 条抗幻觉规则）；
- 条件 B：Guard Prompt（main.GUARD_PROMPT），不做校验；
- 条件 C：Guard Prompt + verify.verify_answer + semantic_verify（与 /qa 实际链路一致）；
- 回答级指标：引用率、程序化校验 fail/warn 率、语义核验支持率/不支率/矛盾率、
  gold span 命中率（粗粒度诊断）、最终拒答率。
- 所有检索片段一次取好复用于三个条件；可在 --repeat 下做重复采样。
用法：
    cd backend && python eval/answer_eval.py
    cd backend && python eval/answer_eval.py --repeat 3 --out eval/answer_eval_report.json
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..")
sys.path.insert(0, BACKEND)

import llm  # noqa: E402
import main  # noqa: E402
import semantic_verify  # noqa: E402
import verify  # noqa: E402

VANILLA_PROMPT = (
    "你是一名科研助手。请基于【原文片段】回答用户问题；"
    "回答中的事实/数值断言用 [1]、[2] 这样的编号标注所引片段。\n\n"
)


def _arg(name, default=""):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def _generate(system_prompt, question, hits):
    prompt = system_prompt + "【原文片段】\n" + verify.build_context(hits) + "\n\n【问题】" + question
    return (llm.chat([{"role": "user", "content": prompt}], temperature=0.2) or "").strip()


def _raw_metrics(rows):
    n = len(rows) or 1
    claims = [c for r in rows for c in (r.get("semantic") or {}).get("claims", [])]
    cites = sum(1 for r in rows if r.get("citations"))
    prog_fail = sum(1 for r in rows if r.get("prog_status") == "fail")
    prog_warn = sum(1 for r in rows if r.get("prog_status") == "warn")
    supported = sum(1 for c in claims if c.get("label") == "supported")
    unsupported = sum(1 for c in claims if c.get("label") == "unsupported")
    contradicted = sum(1 for c in claims if c.get("label") == "contradicted")
    return {
        "n_answers": len(rows),
        "citation_rate": round(cites / n, 4),
        "programmatic_fail_rate": round(prog_fail / n, 4),
        "programmatic_warn_rate": round(prog_warn / n, 4),
        "semantic_checked_answers": sum(
            1 for r in rows if (r.get("semantic") or {}).get("checked")),
        "claims_total": len(claims),
        "claims_supported": supported,
        "claims_unsupported": unsupported,
        "claims_contradicted": contradicted,
        "claim_support_rate": round(supported / len(claims), 4) if claims else None,
        "answers_with_unsupported": sum(
            1 for r in rows if any(c.get("label") == "unsupported" for c in
                                  (r.get("semantic") or {}).get("claims", []))),
        "answers_with_contradicted": sum(
            1 for r in rows if any(c.get("label") == "contradicted" for c in
                                  (r.get("semantic") or {}).get("claims", []))),
        "gold_span_hit_rate": round(sum(1 for r in rows if r.get("gold_hit")) / n, 4),
    }


def _final_metrics(rows):
    n = len(rows) or 1
    return {
        "n_answers": len(rows),
        "refusal_rate": round(sum(1 for r in rows if r.get("final_refused")) / n, 4),
        "accepted_rate": round(sum(1 for r in rows if not r.get("final_refused")) / n, 4),
        "final_gold_span_hit_rate": round(
            sum(1 for r in rows if r.get("final_gold_hit")) / n, 4),
    }


def run(limit=0, repeat=1):
    if not main.papers_meta:
        main.load_state()
    if not main.vs.papers:
        main._restore_vectors()

    qa = json.load(open(os.path.join(HERE, "qa_set.json"), encoding="utf-8"))
    if limit:
        qa = qa[:limit]

    rows = []
    for qi, item in enumerate(qa, 1):
        hits = main._expand_retrieval(item["query"], scope=None, top_k=6)
        if not hits:
            print(f"[{qi}] {item['query'][:50]} 检索无命中，跳过")
            continue
        for rep in range(repeat):
            base_ans = _generate(VANILLA_PROMPT, item["query"], hits)
            guard_ans = _generate(main.GUARD_PROMPT, item["query"], hits)

            for cond, raw in (("vanilla", base_ans), ("guard", guard_ans)):
                v = verify.verify_answer(raw, hits)
                sem = semantic_verify.verify_semantic(raw, hits)
                row = {
                    "condition": cond,
                    "repeat": rep + 1,
                    "query": item["query"],
                    "span": item["span"],
                    "answer": raw,
                    "prog_status": v.get("status"),
                    "prog_reason": v.get("reason"),
                    "citations": sorted(verify.extract_citations(raw)),
                    "semantic": sem,
                    "gold_hit": item["span"].lower() in raw.lower(),
                }
                rows.append(row)

            # 条件 C：与 /qa 实际链路一致（先程序化，再语义；最终可能拒答）
            v_prog = verify.verify_answer(guard_ans, hits)
            v_full = v_prog
            if v_full.get("status") != "fail":
                v_full = semantic_verify.merge_verdict(
                    v_full, semantic_verify.verify_semantic(guard_ans, hits))
            final = verify.finalize_answer(guard_ans, v_full)
            refused = final == verify.REFUSAL_TEXT or final == semantic_verify.SEMANTIC_REFUSAL_TEXT
            rows.append({
                "condition": "guard_verify",
                "repeat": rep + 1,
                "query": item["query"],
                "span": item["span"],
                "answer": final,
                "raw_answer": guard_ans,
                "prog_status": v_prog.get("status"),
                "prog_reason": v_prog.get("reason"),
                "final_verify_status": v_full.get("status"),
                "citations": sorted(verify.extract_citations(guard_ans)),
                "semantic": semantic_verify.verify_semantic(guard_ans, hits),
                "gold_hit": item["span"].lower() in guard_ans.lower(),
                "final_refused": refused,
                "final_gold_hit": item["span"].lower() in final.lower(),
            })
        print(f"[{qi}/{len(qa)}] {item['query'][:60]} done")

    by = {}
    for row in rows:
        by.setdefault(row["condition"], []).append(row)
    report = {
        "n_questions": len(qa),
        "repeat": repeat,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "model": llm.CHAT_MODEL,
        "semantic_model": semantic_verify._judge_model() if semantic_verify.enabled() else "disabled",
        "rerank_model": main.rerank.active_model(),
        "note": (
            "回答级对照实验；检索片段由 main._expand_retrieval 一次取好复用。"
            "条件 A 只要求 [n] 标注；条件 B 使用 GUARD_PROMPT；条件 C 与 /qa 相同"
            "（程序化校验 + LLM 语义核验 + 拒答策略）。gold_span_hit 为 span 子串命中的"
            "粗粒度诊断，不等价于答案正确性；语义核验由 LLM judge 完成，非独立 NLI。"
        ),
        "metrics": {
            "vanilla": _raw_metrics(by.get("vanilla", [])),
            "guard": _raw_metrics(by.get("guard", [])),
            "guard_verify": {
                "raw": _raw_metrics(by.get("guard_verify", [])),
                "final": _final_metrics(by.get("guard_verify", [])),
            },
        },
        "rows": rows,
    }
    return report


def main_cli():
    out = _arg("--out", os.path.join(HERE, "answer_eval_report.json"))
    limit = int(_arg("--limit", "0") or 0)
    repeat = max(1, int(_arg("--repeat", "1") or 1))
    report = run(limit=limit, repeat=repeat)
    os.makedirs(os.path.dirname(out) or HERE, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main_cli()
