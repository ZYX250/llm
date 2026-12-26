"""
semantic_verify.py — 语义级抗幻觉核验（LLM-as-judge）

程序化 verify.py 只能检查「引用编号是否越界」与「数值是否在片段里」；
本模块补上「句子是否被所引片段真正支持」的语义判定：

    对答案中带 [n] 的每个句子 → 只把该句引用的片段交给严格核验提示词：
        supported / unsupported / contradicted
    - contradicted（与片段矛盾）→ fail，拒答；
    - unsupported（片段未支持）→ strict 模式下 fail，否则 warn；
    - JSON 解析失败/网络异常 → skipped（降级，不阻断主链路）。

设计边界（写入文档与答辩口径）：
- 这是 LLM 语义裁判，不是独立 NLI 模型；默认与生成模型同供应商（可用
  SEMANTIC_VERIFY_MODEL 换成其他模型），可能有同源偏好；
- 只核验「带 [n] 的句子」；无引用的泛化表述由 critic.py 的
  uncited_claim 规则提醒；数值/编号的硬校验仍由 verify.py 负责。
"""
import json
import os
import re

import verify

MAX_CLAIMS = 8
MAX_SNIPPET_CHARS = 1400

SEMANTIC_REFUSAL_TEXT = (
    "（已拒答 · 语义核验未通过）回答中的部分断言未被所引片段直接支持或与片段矛盾；"
    "为避免给出无依据的结论，系统不输出该内容。可补充相关论文或换一种问法后重试。"
)

_LABELS = {
    "supported": "supported",
    "entailed": "supported",
    "entailment": "supported",
    "true": "supported",
    "支持": "supported",
    "有依据": "supported",
    "unsupported": "unsupported",
    "not_entailed": "unsupported",
    "notentailed": "unsupported",
    "neutral": "unsupported",
    "insufficient": "unsupported",
    "unknown": "unsupported",
    "不支持": "unsupported",
    "无依据": "unsupported",
    "未支持": "unsupported",
    "部分支持": "unsupported",
    "contradicted": "contradicted",
    "contradiction": "contradicted",
    "refuted": "contradicted",
    "矛盾": "contradicted",
    "冲突": "contradicted",
}


def _env_on(name, default):
    raw = os.getenv(name, default).strip().lower()
    return raw not in ("0", "false", "no", "off", "disabled")


def enabled():
    """是否启用语义核验（SEMANTIC_VERIFY=0 可关闭；需要 API Key）。"""
    if not _env_on("SEMANTIC_VERIFY", "1"):
        return False
    try:
        import llm
        return bool(llm.API_KEY)
    except Exception:
        return False


def strict():
    return _env_on("SEMANTIC_STRICT", "1")


def _claims(answer, hits):
    """抽取带有效 [n] 的句子；只把所引片段交给裁判，控制上下文与成本。"""
    out = []
    n = len(hits)
    for raw in verify.SPLIT_RE.split(answer or ""):
        s = (raw or "").strip()
        if len(s) < 8:
            continue
        if re.search(r"证据不足|无法回答|未能找到|未检索到", s):
            continue
        cites = sorted({int(x) for x in verify.REF_RE.findall(s) if 1 <= int(x) <= n})
        if not cites:
            continue
        out.append({"text": s, "citations": cites})
        if len(out) >= MAX_CLAIMS:
            break
    return out


def _build_messages(claims, hits):
    cited = sorted({c for claim in claims for c in claim["citations"]})
    snippet_lines = []
    for idx in cited:
        h = hits[idx - 1]
        text = re.sub(r"\s+", " ", h.get("text", "") or "").strip()
        snippet_lines.append(
            "[%d] 《%s》第%s页：%s"
            % (idx, h.get("title", ""), h.get("page", "?"), text[:MAX_SNIPPET_CHARS])
        )
    claim_lines = []
    for i, c in enumerate(claims, 1):
        refs = "".join("[%d]" % x for x in c["citations"])
        claim_lines.append("%d. %s（引用片段 %s）" % (i, c["text"], refs))
    system = (
        "你是严格、保守的学术事实核验器。只能根据【引用片段】判断【待核验断言】，"
        "不得使用片段之外的知识。对每个断言给出以下三档之一：\n"
        "- supported：断言中的事实可完全由片段直接推出（允许同义改写，不得添加片段没有的信息）；\n"
        "- unsupported：片段没有提供足够依据，或只沾边、缺少关键限定；\n"
        "- contradicted：断言与片段内容矛盾。\n"
        "只输出 JSON，不要 Markdown/代码围栏："
        '{"verdicts":[{"i":1,"label":"supported|unsupported|contradicted","reason":"一句话中文理由"}]}。'
        "每个断言都必须有且仅有一项，reason 简短。"
    )
    user = "【引用片段】\n" + "\n".join(snippet_lines) + "\n\n【待核验断言】\n" + "\n".join(claim_lines)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def _judge_model():
    model = os.getenv("SEMANTIC_VERIFY_MODEL", "").strip()
    if model:
        return model
    try:
        import llm
        return llm.CHAT_MODEL
    except Exception:
        return "qwen-plus"


def _default_judge(messages):
    import llm

    model = _judge_model()
    return llm.chat(messages, model=model, temperature=0, max_tokens=1600, json_mode=True)


def _parse(content, n_claims):
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    try:
        obj = json.loads(text)
    except Exception:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            raise ValueError("语义核验返回不是 JSON") from None
        obj = json.loads(m.group(0))
    raw_items = obj.get("verdicts") if isinstance(obj, dict) else obj
    if not isinstance(raw_items, list):
        raise ValueError("语义核验 JSON 缺少 verdicts 数组")

    by_index = {}
    for pos, item in enumerate(raw_items, 1):
        if not isinstance(item, dict):
            continue
        i = item.get("i", pos)
        try:
            i = int(i)
        except Exception:
            i = pos
        by_index[i] = item

    verdicts = []
    for i in range(1, n_claims + 1):
        item = by_index.get(i, {})
        raw_label = str(item.get("label", "")).strip()
        label = _LABELS.get(raw_label.lower(), _LABELS.get(raw_label, "unsupported"))
        verdicts.append({
            "i": i,
            "raw_label": raw_label,
            "label": label,
            "reason": str(item.get("reason", "")).strip() or "裁判未给出理由",
        })
    return verdicts


def verify_semantic(answer, hits, judge=None, force=False):
    """返回语义级核验结果；judge 可注入（测试用），否则在启用时调 LLM。"""
    claims = _claims(answer, hits) if hits else []
    base = {
        "checked": False, "ok": True, "status": "skipped",
        "strict": strict(), "claims": [],
        "reason": "", "model": "",
    }
    if not claims:
        base["reason"] = "没有可核验的带引用句子（或答案为空/无片段）"
        return base
    if judge is None and not force and not enabled():
        base["reason"] = "语义核验未启用或无 API Key"
        return base

    base["checked"] = True
    base["model"] = _judge_model()
    try:
        content = (judge or _default_judge)(_build_messages(claims, hits))
        verdicts = _parse(content, len(claims))
    except Exception as e:
        base["reason"] = "语义核验调用失败，已降级为程序化校验：" + str(e)
        return base

    for c, v in zip(claims, verdicts, strict=False):
        v.update({"text": c["text"], "citations": c["citations"]})
    base["claims"] = verdicts
    bad = [v for v in verdicts if v["label"] == "contradicted"]
    weak = [v for v in verdicts if v["label"] == "unsupported"]
    if bad:
        base.update({
            "ok": False, "status": "fail",
            "reason": "语义核验发现与所引片段矛盾的断言：" + bad[0]["text"][:80],
        })
    elif weak and strict():
        base.update({
            "ok": False, "status": "fail",
            "reason": "语义核验发现未被所引片段支持的断言：" + weak[0]["text"][:80],
        })
    elif weak:
        base.update({
            "ok": True, "status": "warn",
            "reason": "语义核验提示：%d 条断言未被所引片段完全支持" % len(weak),
        })
    else:
        base.update({"ok": True, "status": "pass",
                     "reason": "所有带引用断言的语义均被所引片段支持"})
    return base


def merge_verdict(v, sem):
    """把语义核验合并进 verify.verify_answer 的判定；返回新字典（不改原对象）。"""
    out = dict(v)
    out["semantic"] = sem
    if sem.get("status") == "fail":
        out["ok"] = False
        out["status"] = "fail"
        out["reason"] = sem.get("reason") or "语义核验未通过"
        out["refusal"] = SEMANTIC_REFUSAL_TEXT
    elif sem.get("status") == "warn" and out.get("status") == "pass":
        out["status"] = "warn"
        out["reason"] = (out.get("reason") or "") + "；" + (sem.get("reason") or "语义核验提示")
    return out
