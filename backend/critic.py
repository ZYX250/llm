"""
critic.py — Agent 最终回答的校验（P2-1 的 Critic 角色）

在给出答案前做程序化复核（比纯 Prompt 约束强，比人工审核快）：
1. 引用白名单：答案中的 [n] 必须落在本次检索片段 1..N 内（复用 verify.py）；
2. 数值回查：数值必须能在所引片段找到出处（复用 verify.py）；
3. 未标注引用的事实断言：带断言动词且无 [n] 的句子 → warn；
4. 目标覆盖：答案是否覆盖 plan 的关键词（goal_not_addressed → warn）。

数据契约：
    critique(answer, hits, plan=None, verify_result=None) -> {
        "status": "pass|warn|fail",
        "issues": [{"code","severity","detail"}],
        "suggestions": [...],
        "verify": {...},  # 复用 verify 的明细
        "revision_rounds": int,
    }
"""
import re

import verify

CLAIM_VERBS = (" is ", " are ", " uses ", " achieves ", " proposes ", " shows ",
               " consists ", " employs ", " introduces ", " improves ", " reduces ",
               " outperforms ", " applies ", " was trained ", " were trained ",
               " achieves ", " based on ", " relies on ")

_SENT_SPLIT = re.compile(r"[。！？；\n]+|(?<=[.!?])\s+")


def _sentences(answer):
    return [s.strip() for s in _SENT_SPLIT.split(answer or "") if s.strip()]


def _uncited_claims(answer, n_hits):
    out = []
    for s in _sentences(answer):
        if re.search(r"\[\d+\]", s):
            continue
        low = s.lower()
        if any(v in low for v in CLAIM_VERBS) and len(s) > 20:
            out.append(s[:90])
    return out


def _goal_addressed(answer, keywords):
    if not keywords:
        return True
    low = (answer or "").lower()
    return any(k.lower() in low for k in keywords if len(k) >= 2)


def critique(answer, hits, plan=None, verify_result=None):
    v = verify_result or verify.verify_answer(answer, hits)
    issues = []
    for c in v.get("invalid_citations", []):
        issues.append({"code": "citation_out_of_range", "severity": "fail",
                       "detail": "引用编号越界：%s" % c})
    for u in v.get("unverified_numbers", []):
        issues.append({"code": "number_not_found", "severity": "fail",
                       "detail": "数值在检索片段中找不到出处：%s" % u.get("value")})
    for m in v.get("misplaced_numbers", []):
        issues.append({"code": "number_misplaced", "severity": "warn",
                       "detail": "数值存在但不在所引片段：%s" % m.get("value")})
    sem = v.get("semantic") or {}
    sem_fail = sem.get("status") == "fail"
    for claim in (sem.get("claims") or [])[:4]:
        label = claim.get("label")
        if label not in ("contradicted", "unsupported"):
            continue
        issues.append({
            "code": "semantic_" + label,
            "severity": "fail" if (label == "contradicted" or sem_fail) else "warn",
            "detail": "语义核验：%s（%s）" % (
                str(claim.get("text", ""))[:70], str(claim.get("reason", ""))[:80]),
        })
    uncited = _uncited_claims(answer, len(hits))
    if uncited:
        issues.append({"code": "uncited_claim", "severity": "warn",
                       "detail": "未标注 [n] 的事实断言：" + " | ".join(uncited[:2])})
    if plan and plan.get("keywords"):
        if not _goal_addressed(answer, plan["keywords"]):
            issues.append({"code": "goal_not_addressed", "severity": "warn",
                           "detail": "回答未覆盖规划目标关键词：%s" % plan["keywords"][:6]})

    if v.get("status") == "fail":
        status = "fail"
    elif v.get("status") == "warn" or any(i["severity"] == "warn" for i in issues):
        status = "warn"
    else:
        status = "pass"

    suggestions = []
    if any(i["code"] == "goal_not_addressed" for i in issues):
        suggestions.append("补充与用户目标直接相关的结论，并标注 [n] 出处")
    if any(i["code"] == "uncited_claim" for i in issues):
        suggestions.append("给每个事实断言补上 [n] 引用编号")
    if status == "fail":
        suggestions.append("证据不足时应输出保守回答，不要强行下结论")

    return {
        "status": status,
        "issues": issues,
        "suggestions": suggestions,
        "verify": v,
        "revision_rounds": 0,
    }
