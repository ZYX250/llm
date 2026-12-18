"""
agent.py — Agent 编排与工具路由
实现 Task-Planning + Function Calling 风格的 Agent：
1) 把工具注册表(TOOLS)转成 OpenAI tools schema；
2) 让大模型(qwen)自己选工具、填参数、返回 tool_calls；
3) 逐个执行工具并把结果回填上下文，再让模型总结人话回答；
4) 关键词多步计划(plan_agent)作为兜底，保证离线/失败也能用。
"""
import json
import re

import critic
import llm
import verify

# 工具注册表：name / 描述 / 所属模块
TOOLS = [
    {"name": "rag_qa", "module": "模块二·抗幻觉问答", "desc": "对已入库的论文做单篇或多篇 RAG 问答，带原文溯源锚点与置信度"},
    {"name": "dedup", "module": "模块一·语义去重", "desc": "检测文献库中重复/相似版本的论文并给出核对建议"},
    {"name": "read_translate", "module": "模块三·双语阅读", "desc": "列出现有论文供中英对比阅读、逐页翻译"},
    {"name": "arxiv_search", "module": "模块四·论文检索", "desc": "检索 arXiv 最新论文并推荐、标记可复现代码"},
    {"name": "graph_review", "module": "模块五·引用图谱", "desc": "生成引用图谱、找基石/衍生论文、写领域综述与未来方向"},
    {"name": "writing_copilot", "module": "模块六·写作Copilot", "desc": "论文框架、拓扑图脚本(TikZ/Mermaid/Graphviz)、CSV可视化、学术翻译"},
    {"name": "general", "module": "通用", "desc": "无法归类时的一般性回答"},
]

INTENT_RULES = [
    (("问答", "提问", "对比", "区别", "贝塔", "参数", "参考文献", "引用信息", "论文中", "论文里", "超参数", "BLEU"), "rag_qa"),
    (("去重", "重复", "版本", "最新", "相似度"), "dedup"),
    (("翻译", "双语", "对照", "阅读", "划词", "悬停"), "read_translate"),
    (("检索", "搜索", "最新论文", "推荐", "追踪", "arxiv", "arXiv"), "arxiv_search"),
    (("图谱", "综述", "基石", "未来方向", "Future", "引用关系", "衍生"), "graph_review"),
    (("框架", "写作", "Abstract", "拓扑", "TikZ", "Mermaid", "Graphviz", "可视化", "CSV", "图表", "Figure", "英文"), "writing_copilot"),
]

# 工具 → 人话动作标签
TOOL_ACTION = {
    "rag_qa": "知识问答",
    "dedup": "文献去重",
    "read_translate": "双语阅读",
    "arxiv_search": "论文检索",
    "graph_review": "引用图谱",
    "writing_copilot": "写作Copilot",
    "general": "通用",
}


def _tool_desc(name):
    """按名字在 TOOLS 里取描述。

    注册表保持 list 而不是 dict：/agent/tools 要按业务顺序展示六个模块，
    dict 的键序在跨版本不保证；n 只有 7，线性查找的代价可以忽略，
    换来的是「一处定义、两处复用」（schema 与对外清单）而不必维护两份。
    """
    for t in TOOLS:
        if t["name"] == name:
            return t["desc"]
    return ""


def _tools_schema():
    """把 TOOLS 转成 OpenAI function calling schema（general 不暴露，避免误触发）。"""
    out = []
    for t in TOOLS:
        if t["name"] == "general":
            continue
        out.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["desc"] + f"（所属模块：{t['module']}）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string",
                                  "description": "用户针对该工具的请求原文或提炼后的具体问题"},
                    },
                    "required": ["query"],
                },
            },
        })
    return out


def _summarize(out):
    """把工具返回的 dict 压缩成给模型的 tool 结果文本。"""
    if not isinstance(out, dict):
        return str(out)[:1500]
    keys = ("answer", "note", "msg", "notice", "summary", "future", "translated", "framework")
    for k in keys:
        if out.get(k):
            v = out[k]
            return (v[:1500] if isinstance(v, str) else json.dumps(v, ensure_ascii=False))[:1500]
    # 通用：列出关键字段
    safe = {k: (str(v)[:200] if not isinstance(v, dict | list) else v) for k, v in list(out.items())[:6]}
    return json.dumps(safe, ensure_ascii=False)[:1500]


MAX_ROUNDS = 3   # ReAct 最多循环轮数，防止工具之间互相触发造成无限调用


def _plan_of(steps):
    """把执行过的步骤转成前端展示用的 plan（步骤号从 1 开始）。

    单独抽出来是因为「正常收敛」与「轮数用尽/异常兜底」两条路径都要产出
    同一种结构；前端只认一种形状，不必再判断这条 plan 是真实调用还是兜底生成。
    """
    return [{"step": f"步骤{i + 1}", "tool": s["tool"], "action": s["action"]}
            for i, s in enumerate(steps)]


PLAN_SYSTEM = (
    "你是「科研助手 Agent」，负责把按计划执行的工具结果整理成最终中文回答。"
    "工具结果来自已入库论文、引用图谱、arXiv 检索等，必须严格依据它们回答，不得编造。"
    "涉及事实、数值、结论时，在句末用 [n] 标注对应的工具结果编号；"
    "如果结果不足以回答，请明确说明证据不足。回答最后说明可以去哪个模块查看或继续操作。"
)

_CITE_RE = re.compile(r"\[\d+\]")


def _obs_text(out, limit=2500):
    """把一次工具结果变成给模型看/给 Critic 比对的文本；去掉原回答自带的 [n]，
    避免与本次「工具结果编号」混淆（模型重新按 [1]..[N] 标注）。"""
    if isinstance(out, dict):
        ans = out.get("answer")
        if isinstance(ans, str) and ans.strip():
            t = _CITE_RE.sub("", ans).strip()
            srcs = out.get("sources") or []
            if srcs:
                t += "\n来源：" + "; ".join(
                    "《%s》p%s" % (s.get("title", ""), s.get("page", "")) for s in srcs[:6]
                )
            return t[:limit]
    return _CITE_RE.sub("", _summarize(out))[:limit]


def _critic_result(answer, observations, plan):
    hits = [{"title": "工具 %s 结果" % o["tool"], "page": 0, "text": o["text"]}
            for o in observations]
    v = verify.verify_answer(answer, hits)
    c = critic.critique(answer, hits, plan=plan, verify_result=v)
    return v, c


def _run_planned(query, history, run_tool, plan):
    """按 planner.make_plan 给出的顺序执行工具，再让模型汇总，最后过 Critic。"""
    steps = []
    observations = []
    try:
        for i, s in enumerate(plan.get("steps") or [], 1):
            name = s.get("tool", "")
            q = ((s.get("params") or {}).get("query")) or query
            try:
                out = run_tool(name, q) if run_tool else {"note": "工具未绑定"}
            except Exception as e:
                out = {"msg": str(e)}
            step = {"tool": name, "action": TOOL_ACTION.get(name, name),
                    "round": i, "planned": True}
            steps.append(step)
            observations.append({"tool": name, "text": _obs_text(out)})
            yield "step", step

        messages = [{"role": "system", "content": PLAN_SYSTEM}]
        if history:
            messages += history[-8:]
        messages.append({"role": "user", "content": query})
        ctx = "\n\n".join(
            "[%d] %s 结果：\n%s" % (i, o["tool"], o["text"])
            for i, o in enumerate(observations, 1)
        )
        messages.append({
            "role": "user",
            "content": "已按计划执行以下工具（按执行顺序编号）：\n" + ctx +
                       "\n\n请基于以上结果回答用户的问题；数字或事实断言用 [n] 标注对应编号；"
                       "证据不足请说明；最后说明可去哪个模块查看。",
        })
        raw = llm.chat_message(messages, temperature=0.2)
        answer = (raw.get("content") or "").strip() or "已按计划完成相关操作，请前往对应模块查看。"
        v, crit = _critic_result(answer, observations, plan)
        if crit.get("status") == "fail":
            issues = "; ".join(
                "%s：%s" % (i.get("code", ""), i.get("detail", ""))
                for i in (crit.get("issues") or [])[:4]
            )
            messages.append({"role": "assistant", "content": answer})
            messages.append({
                "role": "user",
                "content": "上一次回答未通过 Critic 校验（%s）。请重写：只使用上面的工具结果，"
                           "所有数值或事实断言用 [n] 标注来源编号；证据不足就明确说明。" % issues,
            })
            raw2 = llm.chat_message(messages, temperature=0.1)
            answer2 = (raw2.get("content") or "").strip() or answer
            v2, crit2 = _critic_result(answer2, observations, plan)
            crit2["revision_rounds"] = 1
            if crit2.get("status") == "fail":
                answer2 = verify.finalize_answer(answer2, v2)
            answer, v, crit = answer2, v2, crit2
        yield "final", {
            "answer": answer,
            "plan": _plan_of(steps),
            "verify": v,
            "critic": crit,
            "plan_source": plan.get("source", ""),
        }
    except Exception as e:
        yield "final", {"plan": _plan_of(steps), "answer": "", "error": str(e)}


def run_plan_events(query, history=None, run_tool=None, plan=None):
    """ReAct 编排：act(调工具) → observe(回填工具结果) → reason(下一轮决策)，逐轮循环。

    每轮都把上一轮的工具结果交给模型，由它自己决定「继续调工具」还是「直接作答」；
    最多 MAX_ROUNDS 轮，用尽后强制收敛成一次不带 tools 的回答。
    生成器产出 ("step", {...}) 与 ("final", result)，供 /agent/chat（收集）
    和 /agent/chat/stream（SSE 逐步推送）共用同一套逻辑。
    """
    if isinstance(plan, dict) and plan.get("steps"):
        yield from _run_planned(query, history, run_tool, plan)
        return
    system = (
        "你是「科研助手 Agent」，帮助用户完成论文解析、知识问答、引用图谱、综述与写作辅助等科研任务。"
        "你可以直接调用下面这些工具完成任务。调用工具后，先判断工具结果是否已经足够回答用户；"
        "如果还需要别的工具或还需要补充查询，可以继续调用；如果已经足够，就直接给出最终中文回答，"
        "并说明应该去哪个模块查看或操作。若某工具提示需要先上传论文，请如实转达。不要编造工具没有返回的信息。"
        "\n\n【硬性规则】只要用户的问题涉及已入库论文的具体内容、实验数据、结论或需要引用原文，"
        "必须先调用 rag_qa 检索，拿到片段后才组织回答；不得凭模型自身记忆直接作答。"
        "涉及重复/版本判断先调 dedup，涉及引用关系/综述先调 graph_review。"
    )
    messages = [{"role": "system", "content": system}]
    if history:
        messages += history[-8:]  # 保留最近上下文做记忆
    messages.append({"role": "user", "content": query})

    steps = []
    try:
        for rnd in range(1, MAX_ROUNDS + 1):
            msg = llm.chat_message(messages, tools=_tools_schema(), temperature=0.2)
            calls = msg.get("tool_calls") or []
            if not calls:
                # 模型判断无需（或无需再）调用工具：本句即最终回答
                answer = (msg.get("content") or "").strip() or "已理解你的需求。"
                yield "final", {"answer": answer, "plan": _plan_of(steps)}
                return

            messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
            for i, c in enumerate(calls):
                fn = c.get("function") or {}
                name = fn.get("name", "")
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except Exception:
                    args = {}
                q = args.get("query") or query
                action = TOOL_ACTION.get(name, name)
                try:
                    out = run_tool(name, q) if run_tool else {"note": "工具未绑定"}
                except Exception as e:
                    out = {"msg": str(e)}
                step = {"tool": name, "action": action, "round": rnd}
                steps.append(step)
                yield "step", step
                messages.append({
                    "role": "tool",
                    "tool_call_id": c.get("id", f"call_{i}"),
                    "content": _summarize(out),
                })

        # 轮数用尽：不再给 tools，强制模型基于已有工具结果收敛成回答
        final = llm.chat_message(messages, temperature=0.2)
        yield "final", {"answer": (final.get("content") or "已完成相关操作，请前往对应模块查看。").strip(),
                        "plan": _plan_of(steps)}
    except Exception as e:
        # 兜底：关键词多步计划（保证离线/接口异常时仍有可展示的步骤）
        plan = plan_agent(query)
        yield "final", {"plan": plan, "answer": "", "error": str(e)}


def run_plan(query, history=None, run_tool=None, plan=None):
    """同步版本：把 run_plan_events 收集成 (steps, result)。"""
    steps, result = [], {}
    for ev, data in run_plan_events(query, history, run_tool, plan):
        if ev == "step":
            steps.append(data)
        else:
            result = data
    if not steps and result.get("plan"):
        steps = result["plan"]   # 兜底路径的步骤
    return steps, result


def route_intent(query):
    """关键词优先，命中失败再走大模型。"""
    q = query.lower()
    for keys, tool in INTENT_RULES:
        if any(k.lower() in q for k in keys):
            return tool
    # 大模型兜底
    try:
        prompt = (
            "根据用户请求，从下列工具中选一个最合适的，只输出工具名：\n"
            + "\n".join(f"- {t['name']}: {t['desc']}" for t in TOOLS)
            + f"\n\n用户请求：{query}\n输出："
        )
        ans = llm.chat([{"role": "user", "content": prompt}], temperature=0).strip().lower()
        for t in TOOLS:
            if t["name"] in ans:
                return t["name"]
    except Exception:
        pass
    return "general"


def plan_agent(query):
    """兜底多步计划：解析出可能命中的多个工具，按顺序去重。"""
    q = query.lower()
    tools = []
    for keys, tool in INTENT_RULES:
        if any(k.lower() in q for k in keys) and tool not in tools:
            tools.append(tool)
    if not tools:
        tools = [route_intent(query)]
    return [{
        "step": f"步骤{i + 1}",
        "tool": t,
        "action": TOOL_ACTION.get(t, t),
        "desc": _tool_desc(t),
    } for i, t in enumerate(tools, 1)]


def describe_tools():
    """对外工具清单：给 /agent/tools 与前端「能力介绍」用。

    特意不直接返回 TOOLS 本体：module 字段对模型没有意义（schema 里已剔除），
    但对前端有用——回答完之后要提示用户「去哪个模块查看」，
    所以这层投影是给两种消费者各取所需，而不是图省事暴露内部结构。
    """
    return [{"name": t["name"], "module": t["module"], "desc": t["desc"]} for t in TOOLS]
