"""
planner.py — Agent 任务规划（P2-1）

在执行前把用户意图拆成「有序多步工具计划」，含参数与理由。
- 规则路径：关键词 → 有序工具序列（离线可复现、可测试）；
- LLM 路径：可用时用 JSON 模式让模型精排/补参数，失败回退规则路径。

数据契约：
    make_plan(query, history=None) -> {
        "goal": str, "keywords": [...], "source": "rule|llm",
        "steps": [{"id":"step-1","tool":"rag_qa","params":{"query":...},"why":str}],
    }
"""
import re

# 工具能力描述（与 agent.TOOLS 对齐；params 只声明，不在这里执行）
TOOL_SPECS = [
    {"name": "rag_qa", "desc": "对已入库论文做单篇/多篇 RAG 问答，带原文溯源锚点",
     "params": ["query", "paper_ids", "top_k"]},
    {"name": "dedup", "desc": "检测文献库重复/相似版本并给出核对建议", "params": ["query"]},
    {"name": "read_translate", "desc": "列出入库论文供双语对照阅读与翻译", "params": ["query"]},
    {"name": "arxiv_search", "desc": "检索 arXiv 最新论文并推荐", "params": ["query"]},
    {"name": "graph_review", "desc": "生成引用图谱、找基石/衍生论文、写综述与未来方向", "params": ["query"]},
    {"name": "writing_copilot", "desc": "论文框架、拓扑脚本、CSV 可视化、学术翻译", "params": ["query"]},
    {"name": "ingest_papers", "desc": "按论文名/arXiv 编号/参考文献自动下载入库并解析",
     "params": ["query", "references", "max_results"]},
    {"name": "validate_ideas", "desc": "校验 Future Work 是否已被后续论文解决（时间线+相似度）",
     "params": ["scope"]},
    {"name": "general", "desc": "无法归类时的一般性回答", "params": ["query"]},
]

# 意图 → 有序工具序列（同意图可多步，按规则顺序累加）
INTENT_RULES = [
    (("入库", "下载", "自动抓取", "加入文献库", "参考文献列表", "ingest",
      "把这篇", "收录"), ["ingest_papers"]),
    (("已被解决", "旧 idea", "旧idea", "idea 校验", "validate_ideas", "是否解决"),
     ["validate_ideas", "graph_review"]),
    (("对比", "区别", "比较", " vs ", "演变", "演进", "继承", "异同"), ["rag_qa", "graph_review"]),
    (("去重", "重复", "版本", "最新", "相似", "v1", "v7", "diff"), ["dedup"]),
    (("翻译", "双语", "对照", "阅读", "划词", "悬停"), ["read_translate"]),
    (("检索", "搜索", "最新论文", "推荐", "追踪", "arxiv"), ["arxiv_search"]),
    (("图谱", "综述", "基石", "未来方向", "future", "引用关系", "衍生"), ["graph_review"]),
    (("框架", "写作", "abstract", "拓扑", "tikz", "mermaid", "graphviz",
      "可视化", "csv", "图表", "figure", "英文"), ["writing_copilot"]),
    (("问答", "提问", "参数", "参考文献", "引用信息", "论文中", "论文里", "超参数",
      "bleu", "作者", "摘要", "结论", "创新"), ["rag_qa"]),
]

_STOP = {"the", "and", "for", "with", "that", "this", "our", "are", "was", "were",
         "has", "have", "had", "not", "but", "from", "into", "over", "such", "what",
         "how", "which", "does", "whats"}


def extract_keywords(query):
    q = (query or "").lower()
    words = [w for w in re.findall(r"[a-z][a-z0-9_\-]{2,}", q) if w not in _STOP]
    cjk = re.findall(r"[\u4e00-\u9fff]", q)
    bigrams = [cjk[i] + cjk[i + 1] for i in range(len(cjk) - 1)]
    return words + bigrams


def _rule_steps(query):
    q = (query or "").lower()
    tools = []
    for keys, ts in INTENT_RULES:
        if any(k.lower() in q for k in keys):
            for t in ts:
                if t not in tools:
                    tools.append(t)
    if not tools:
        tools = ["rag_qa"]
    steps = []
    for i, t in enumerate(tools, 1):
        steps.append({
            "id": "step-%d" % i,
            "tool": t,
            "params": {"query": query},
            "why": "关键词意图路由到 %s" % t,
        })
    return steps


def _llm_steps(query):
    """LLM 精排（可选）；失败时抛异常由调用方回退规则。"""
    import llm
    prompt = (
        "把用户需求拆成有序工具步骤，只输出 JSON。可用工具："
        + ", ".join(t["name"] for t in TOOL_SPECS)
        + f"\n用户需求：{query}\n"
        + "规划规则：\n"
        + "1) 只选完成需求必需的工具，避免堆叠无关步骤；\n"
        + "2) 同一工具不要重复；\n"
        + "3) 对比/继承/区别/异同：必须同时包含 rag_qa 与 graph_review；\n"
        + "4) 检索/推荐/追踪 → arxiv_search；翻译/阅读 → read_translate；"
          "版本/重复 → dedup；图谱/综述/未来方向 → graph_review；"
          "写作/框架/拓扑/可视化 → writing_copilot；论文内容问答 → rag_qa；\n"
        + '输出格式：{"steps":[{"tool":"rag_qa","params":{"query":"..."}}]}\n输出：'
    )
    raw = llm.chat([{"role": "user", "content": prompt}], temperature=0, json_mode=True)
    obj = __import__("json").loads(raw)
    steps = obj.get("steps", []) if isinstance(obj, dict) else []
    valid = [t["name"] for t in TOOL_SPECS]
    out = []
    seen = set()
    for s in steps:
        if not isinstance(s, dict) or s.get("tool") not in valid:
            continue
        params = dict(s.get("params") or {})
        # 契约兜底：LLM 有时漏掉 params/query，下游执行器需要它
        if not params.get("query"):
            params["query"] = query
        key = (s["tool"], params["query"])
        if key in seen:
            continue
        seen.add(key)
        desc = next((t["desc"] for t in TOOL_SPECS if t["name"] == s["tool"]), "")
        out.append({"id": "step-%d" % (len(out) + 1), "tool": s["tool"],
                    "params": params, "why": s.get("why") or ("LLM 规划：" + desc)})
    return out or _rule_steps(query)


def make_plan(query, history=None):
    steps = _rule_steps(query)
    source = "rule"
    try:
        import llm
        if llm.API_KEY:
            steps = _llm_steps(query)
            source = "llm"
    except Exception:
        steps = _rule_steps(query)
        source = "rule"
    return {
        "goal": (query or "").strip(),
        "keywords": extract_keywords(query),
        "source": source,
        "steps": steps,
    }
