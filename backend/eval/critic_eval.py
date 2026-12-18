"""程序化校验基准（verify + Critic）。

默认离线：读取 critic_cases.json（合成样例），逐条运行 verify.verify_answer 与
critic.critique，输出状态准确率、fail 精确率/召回率/F1、混淆矩阵与按错误类型统计。
另单列 2 条已知盲区探针（无引用数值句、语义蕴含未校验），不混入主指标。

用法：cd backend && python eval/critic_eval.py
产出：eval/critic_eval_report.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..")
sys.path.insert(0, BACKEND)

import critic  # noqa: E402
import verify  # noqa: E402

CASES_PATH = os.path.join(HERE, "critic_cases.json")
REPORT_PATH = os.path.join(HERE, "critic_eval_report.json")
LABELS = ["pass", "warn", "fail"]


def _prf(gold, pred, pos):
    tp = sum(1 for g, p in zip(gold, pred, strict=True) if g == pos and p == pos)
    fp = sum(1 for g, p in zip(gold, pred, strict=True) if g != pos and p == pos)
    fn = sum(1 for g, p in zip(gold, pred, strict=True) if g == pos and p != pos)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}


def _confusion(gold, pred):
    m = {g: {p: 0 for p in LABELS} for g in LABELS}
    for g, p in zip(gold, pred, strict=True):
        m[g][p] += 1
    return m


def _metrics(gold, pred):
    return {
        "status_accuracy": round(sum(g == p for g, p in zip(gold, pred, strict=True)) / (len(gold) or 1), 4),
        "fail": _prf(gold, pred, "fail"),
        "warn": _prf(gold, pred, "warn"),
        "confusion": _confusion(gold, pred),
    }


def _run(cases, hit_sets):
    rows = []
    for c in cases:
        hits = hit_sets[c["hit_set"]]
        v = verify.verify_answer(c["answer"], hits)
        cr = critic.critique(c["answer"], hits, plan=c.get("plan"), verify_result=v)
        rows.append({
            "id": c["id"],
            "label": c["label"],
            "answer": c["answer"],
            "expected_verify_status": c["expected_verify_status"],
            "actual_verify_status": v["status"],
            "expected_critic_status": c["expected_critic_status"],
            "actual_critic_status": cr["status"],
            "critic_issue_codes": [i.get("code") for i in cr.get("issues", [])],
            "verify_reason": v.get("reason", ""),
        })
    return rows


def main():
    data = json.load(open(CASES_PATH, encoding="utf-8"))
    cases, hit_sets = data["cases"], data["hit_sets"]
    rows = _run(cases, hit_sets)

    gv = [r["expected_verify_status"] for r in rows]
    av = [r["actual_verify_status"] for r in rows]
    gc = [r["expected_critic_status"] for r in rows]
    ac = [r["actual_critic_status"] for r in rows]

    per_label = {}
    for r in rows:
        d = per_label.setdefault(r["label"], {"n": 0, "verify_ok": 0, "critic_ok": 0})
        d["n"] += 1
        d["verify_ok"] += r["expected_verify_status"] == r["actual_verify_status"]
        d["critic_ok"] += r["expected_critic_status"] == r["actual_critic_status"]

    limitations = []
    for p in data.get("known_limitations", []):
        hits = hit_sets[p["hit_set"]]
        v = verify.verify_answer(p["answer"], hits)
        cr = critic.critique(p["answer"], hits, plan=p.get("plan"), verify_result=v)
        limitations.append({
            **p,
            "actual_verify_status": v["status"],
            "actual_critic_status": cr["status"],
        })

    report = {
        "n_cases": len(rows),
        "verify": _metrics(gv, av),
        "critic": _metrics(gc, ac),
        "per_label": per_label,
        "known_limitations": limitations,
        "rows": rows,
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    summary = {k: v for k, v in report.items() if k not in ("rows", "per_label")}
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
