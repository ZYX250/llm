"""
agent.py — 多角色 Agent 状态机与工具编排
生产路径使用 PlannerAgent → ExecutorAgent → WriterAgent → CriticAgent 的显式状态机：
1) PlannerAgent 产出/接收有序工具计划；
2) ExecutorAgent 按计划执行工具并收集证据；
3) WriterAgent 基于证据撰写/修订答案；
4) CriticAgent 做程序化校验，失败时触发 Writer 修订；
5) `/agent/chat/stream` 会推送 state / step / token / replace / final 事件。
"""
import json
import os
import re

import critic
import llm
import planner
import semantic_verify
import verify
from tool_schemas import REACT_TOOLS

# 工具注册表：name / 描述 / 所属模块
TOOLS = [
    {"name": "rag_qa", "module": "模块二·抗幻觉问答", "desc": "对已入库的论文做单篇或多篇 RAG 问答，带原文溯源锚点与置信度"},
    {"name": "dedup", "module": "模块一·语义去重", "desc": "检测文献库中重复/相似版本的论文并给出核对建议"},
    {"name": "read_translate", "module": "模块三·双语阅读", "desc": "列出现有论文供中英对比阅读、逐页翻译"},
    {"name": "arxiv_search", "module": "模块四·论文检索", "desc": "检索 arXiv 最新论文并推荐、校验 GitHub 可复现性"},
    {"name": "graph_review", "module": "模块五·引用图谱", "desc": "生成引用图谱、找基石/衍生论文、写领域综述与未来方向"},
    {"name": "writing_copilot", "module": "模块六·写作Copilot", "desc": "论文框架、拓扑图脚本(TikZ/Mermaid/Graphviz)、CSV可视化、学术翻译"},
    {"name": "ingest_papers", "module": "模块四·自动入库", "desc": "按论文名/arXiv 编号/参考文献列表自动下载入库并解析"},
    {"name": "validate_ideas", "module": "模块五·旧 idea 校验", "desc": "程序化校验 Future Work 是否已被后续 arXiv 论文解决"},
    {"name": "general", "module": "通用", "desc": "无法归类时的一般性回答"},
]

# 工具 → 人话动作标签
TOOL_ACTION = {
    "rag_qa": "知识问答",
    "dedup": "文献去重",
    "read_translate": "双语阅读",
    "arxiv_search": "论文检索",
    "graph_review": "引用图谱",
    "writing_copilot": "写作Copilot",
    "ingest_papers": "论文自动入库",
    "validate_ideas": "旧 idea 校验",
    "general": "通用",
}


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
    "补充约束：只能复述工具结果里明确出现的事实；不要补充工具结果之外的作者、年份、会议、"
    "venue、发表状态或实验数据，也不要纠正/猜测工具结果里的元数据。若某个工具结果自身包含"
    " [1][2] 等内部编号，这些不是本次工具结果编号，禁止原样复用；最终 [n] 只能对应工具结果"
    "列表 1..N。"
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
        # 图谱/检索等工具输出里常有列表；先把列表长度显式写进观察，
        # Writer 引用「N 个节点 / N 条边」时才能通过数值回查（避免它自行推断计数）。
        counts = ["%s=%d" % (k, len(v)) for k, v in out.items() if isinstance(v, list)]
        prefix = ("统计：" + "，".join(counts) + "。\n") if counts else ""
        return (prefix + _CITE_RE.sub("", _summarize(out)))[:limit]
    return _CITE_RE.sub("", _summarize(out))[:limit]


def _critic_result(answer, observations, plan):
    hits = [{"title": "工具 %s 结果" % o["tool"], "page": 0, "text": o["text"]}
            for o in observations]
    v = verify.verify_answer(answer, hits)
    if v.get("status") != "fail":
        v = semantic_verify.merge_verdict(v, semantic_verify.verify_semantic(answer, hits))
    c = critic.critique(answer, hits, plan=plan, verify_result=v)
    return v, c


class AgentStateMachine:
    """多角色 Agent 状态机（共享黑板 + 显式状态转移）。

    角色：PlannerAgent → ExecutorAgent → WriterAgent → CriticAgent（失败触发 Writer 修订）
    状态：planning → executing → drafting ⇄ critiquing/revising → done/refused

    事件：
      state   {from, state, agent, reason, ...}   状态迁移 / 角色交接
      step    {tool, action, ...}                  ExecutorAgent 的工具调用
      token   {delta, agent}                      WriterAgent 的流式 token
      replace {text, reason}                      修订前清空已展示的草稿
      final   {answer, plan, verify, critic, ...} 最终结果
    """

    MAX_REVISIONS = 1
    MAX_REACT_STEPS = 6

    def __init__(self, query, history=None, run_tool=None, plan=None, stream=False):
        self.query = query
        self.history = history or []
        self.run_tool = run_tool
        self.plan = plan
        self.stream = stream
        self.state = "init"
        self.trace = []
        self.steps = []
        self.observations = []
        self.draft = ""
        self.verdict = None
        self.crit = None
        self.revision_rounds = 0

    def _transition(self, to, agent, reason="", **extra):
        event = {"from": self.state, "state": to, "agent": agent, "reason": reason}
        event.update(extra)
        self.state = to
        self.trace.append(event)
        return "state", event

    def _fallback_plan(self):
        return {"goal": self.query, "keywords": [], "source": "fallback",
                "steps": [{"id": "step-1", "tool": "rag_qa",
                           "params": {"query": self.query}, "why": "planner 兜底"}]}

    def _get_plan(self):
        if isinstance(self.plan, dict) and self.plan.get("steps"):
            return self.plan
        if self.plan is None:
            try:
                p = planner.make_plan(self.query)
                if isinstance(p, dict) and p.get("steps"):
                    return p
            except Exception:
                pass
        return self._fallback_plan()

    def _execute(self, plan):
        for i, s in enumerate(plan.get("steps") or [], 1):
            name = s.get("tool", "")
            q = ((s.get("params") or {}).get("query")) or self.query
            try:
                out = self.run_tool(name, q) if self.run_tool else {"note": "工具未绑定"}
            except Exception as e:
                out = {"msg": str(e)}
            step = {"tool": name, "action": TOOL_ACTION.get(name, name),
                    "round": i, "planned": True, "agent": "ExecutorAgent",
                    "state": "executing"}
            self.steps.append(step)
            self.observations.append({"tool": name, "text": _obs_text(out)})
            yield "step", step

    def _messages(self, issues=""):
        messages = [{"role": "system", "content": PLAN_SYSTEM}]
        if self.history:
            messages += self.history[-8:]
        messages.append({"role": "user", "content": self.query})
        ctx = "\n\n".join(
            "[%d] 工具 %s 的结果：\n%s" % (i, o["tool"], o["text"])
            for i, o in enumerate(self.observations, 1)
        )
        messages.append({
            "role": "user",
            "content": "已按计划执行以下工具（按执行顺序编号）：\n" + ctx +
                       "\n\n请基于以上结果回答用户的问题；数字或事实断言用 [n] 标注对应编号；"
                       "证据不足请说明；最后说明可去哪个模块查看。",
        })
        if issues and self.draft:
            messages.append({"role": "assistant", "content": self.draft})
            messages.append({
                "role": "user",
                "content": "上一次回答未通过 Critic 校验（%s）。请重写：只使用上面的工具结果，"
                           "所有数值或事实断言用 [n] 标注来源编号；证据不足就明确说明。" % issues,
            })
        return messages

    def _chat_write(self, messages):
        raw = llm.chat_message(messages, temperature=0.2)
        return (raw.get("content") or "").strip()

    def _stream_write(self, messages):
        text = ""
        for delta in llm.stream_chat(messages, temperature=0.2):
            if not delta:
                continue
            if not text and delta.startswith("错误："):
                raise RuntimeError(delta)
            text += delta
            yield "token", {"delta": delta, "agent": "WriterAgent"}
        return text

    # ---------------- ReAct：模型自主 Function Calling ----------------
    REACT_SYSTEM = (
        "你是「科研助手 Agent」，必须优先调用工具完成科研任务。规则：\n"
        "1. 只要任务涉及已入库论文的事实/实验设置/超参数/指标/创新点、多论文对比、文献库、"
        "引用图谱/综述、arXiv 检索/追踪、去重、论文框架/绘图/CSV、翻译/润色/双语阅读，就必须先"
        "调用对应工具，不得直接凭记忆回答；只有不需要外部证据的寒暄才可直接回复。\n"
        "2. 工具选择：论文内容/实验设置/指标/创新点/多论文对比 → rag_qa；领域综述/引用图谱/"
        "论文继承与影响关系 → graph_review；检索 arXiv → arxiv_search；重复/版本检测 → dedup；"
        "列论文/翻译/润色/双语阅读 → read_translate；论文框架/绘图脚本/CSV 可视化 → "
        "writing_copilot；仅当用户明确要求下载/入库时才用 ingest_papers；旧 idea 校验 → "
        "validate_ideas。\n"
        "3. 对比两篇论文的继承/引用关系：先 rag_qa，再 graph_review。\n"
        "4. 用户说「这篇论文/本文/该研究」时，默认指文献库中已入库论文，直接调用 rag_qa 检索，"
        "不要反问论文标题/编号；用户要求翻译或润色但未给出原文时，先调用 read_translate 列出"
        "可处理论文。\n"
        "5. 不要重复调用同一工具；最多调用 4 轮；工具结果足够后立即总结并停止调用。\n"
        "6. 最终回答必须严格依据工具结果，禁止编造；涉及事实/数值/结论时，用 [n] 标注第 n 个"
        "工具结果（按工具调用顺序编号），多个结果写 [1][2]。工具结果不足或调用失败时明确说明，"
        "不要猜测。\n"
        "7. 用中文回答，简洁、有条理；最后可提示用户去对应模块查看。"
    )

    CHAT_ONLY_RE = re.compile(
        r"^(?:你好|您好|hi|hello|hey|谢谢|再见|你是谁|你能做什么|介绍一下你自己)[!！。.\s]*$",
        re.I,
    )

    def _react_enabled(self):
        if self.plan is not None:
            return False
        if os.getenv("AGENT_REACT", "1").strip() in ("0", "false", "False"):
            return False
        return bool(llm.API_KEY)

    def _force_tool_first(self):
        """研究类请求第一轮强制至少调用一个工具，避免 ReAct 凭记忆直接作答。"""
        if os.getenv("AGENT_FORCE_TOOLS", "1").strip() in ("0", "false", "False"):
            return False
        return not bool(self.CHAT_ONLY_RE.match((self.query or "").strip()))

    def _react_messages(self):
        msgs = [{"role": "system", "content": self.REACT_SYSTEM}]
        if self.history:
            msgs += self.history[-8:]
        msgs.append({"role": "user", "content": self.query})
        return msgs

    def _parse_tool_call(self, index, tc):
        fn = (tc or {}).get("function") or {}
        name = fn.get("name") or ""
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {}
        return name, args, (tc or {}).get("id") or ("call_%d" % index)

    def _call_tool(self, name, args):
        q = args.get("query") or self.query
        if not self.run_tool:
            return {"note": "工具未绑定"}
        try:
            return self.run_tool(name, q, args)
        except TypeError:
            # 兼容旧的两参数工具实现
            return self.run_tool(name, q)

    def _react_phase(self):
        """ReAct 执行阶段：模型可多轮 tool_calls，观察工具结果后继续规划或收敛。"""
        yield self._transition("planning", "PlannerAgent",
                               "ReAct：模型自主规划并按需调用工具")
        messages = self._react_messages()
        self._react_draft = ""
        executing = False
        for round_no in range(1, self.MAX_REACT_STEPS + 1):
            force = round_no == 1 and self._force_tool_first()
            resp = llm.chat_message(
                messages, tools=REACT_TOOLS, temperature=0.2,
                tool_choice="required" if force else "auto",
            )
            if isinstance(resp, str):
                resp = {"content": resp}
            tcs = list((resp or {}).get("tool_calls") or [])
            content = str((resp or {}).get("content") or "").strip()
            if not tcs:
                self._react_draft = content
                break
            if not executing:
                executing = True
                yield self._transition("executing", "ExecutorAgent",
                                       "ReAct：执行模型发起的工具调用")
            messages.append({"role": "assistant", "content": content or None, "tool_calls": tcs})
            for tc in tcs:
                name, args, call_id = self._parse_tool_call(len(self.steps) + 1, tc)
                out = self._call_tool(name, args)
                step = {"tool": name, "action": TOOL_ACTION.get(name, name),
                        "round": round_no, "planned": False, "agent": "ExecutorAgent",
                        "state": "executing", "args": args}
                self.steps.append(step)
                obs = _obs_text(out)
                self.observations.append({"tool": name, "text": obs, "args": args})
                yield "step", dict(step)
                idx = len(self.observations)
                messages.append({
                    "role": "tool", "tool_call_id": call_id, "name": name,
                    "content": "[%d] 工具 %s 的结果：\n%s" % (idx, name, obs),
                })
        self.plan = {
            "goal": self.query,
            "keywords": planner.extract_keywords(self.query),
            "source": "react",
            "steps": [
                {"id": "step-%d" % (i + 1), "tool": s["tool"],
                 "params": {"query": (s.get("args") or {}).get("query") or self.query,
                            **(s.get("args") or {})},
                 "why": "ReAct 模型自主决策"}
                for i, s in enumerate(self.steps)
            ],
        }

    def _write_and_critique(self, initial_draft=""):
        """Writer → Critic 循环（失败触发有限次修订），ReAct 与固定路径共用。"""
        issues = ""
        need_write = True
        if initial_draft.strip():
            self.draft = initial_draft.strip()
            need_write = False
            yield self._transition("drafting", "WriterAgent",
                                   "采用 ReAct 模型基于工具结果的回答")
            if self.stream:
                for k in range(0, len(self.draft), 24):
                    yield "token", {"delta": self.draft[k:k + 24], "agent": "WriterAgent"}
        while True:
            if need_write:
                target = "revising" if self.revision_rounds else "drafting"
                yield self._transition(target, "WriterAgent",
                                       "根据 Critic 反馈修订" if issues else "根据工具结果撰写草稿")
                if self.stream and issues:
                    yield "replace", {"text": "", "agent": "WriterAgent",
                                      "reason": "Critic 未通过，重写回答"}
                messages = self._messages(issues)
                if self.stream:
                    text = yield from self._stream_write(messages)
                else:
                    text = self._chat_write(messages)
                self.draft = (text or "").strip() or "已按计划完成相关操作，请前往对应模块查看。"
                need_write = False
            yield self._transition("critiquing", "CriticAgent", "执行引用/数值/目标校验")
            v, crit = _critic_result(self.draft, self.observations, self.plan)
            self.verdict, self.crit = v, crit
            if crit.get("status") != "fail" or self.revision_rounds >= self.MAX_REVISIONS:
                break
            self.revision_rounds += 1
            issues = "; ".join(
                "%s：%s" % (i.get("code", ""), i.get("detail", ""))
                for i in (crit.get("issues") or [])[:4]
            )
            need_write = True

        self.crit["revision_rounds"] = self.revision_rounds
        if self.crit.get("status") == "fail":
            answer = verify.finalize_answer(self.draft, self.verdict)
            yield self._transition("refused", "AgentStateMachine", "Critic 未通过，拒答")
        else:
            answer = self.draft
            yield self._transition("done", "AgentStateMachine", "Critic 通过")
        yield "final", {
            "answer": answer,
            "plan": _plan_of(self.steps),
            "planned_steps": self.plan.get("steps") or [],
            "verify": self.verdict,
            "critic": self.crit,
            "plan_source": self.plan.get("source", ""),
            "states": self.trace,
            "revision_rounds": self.revision_rounds,
        }

    def _run_fixed(self):
        self.plan = self._get_plan()
        yield self._transition("planning", "PlannerAgent", "生成有序工具计划",
                               plan=self.plan, plan_source=self.plan.get("source", ""))
        yield self._transition("executing", "ExecutorAgent",
                               "执行 %d 个计划步骤" % len(self.plan.get("steps") or []))
        yield from self._execute(self.plan)
        yield from self._write_and_critique("")

    def run(self):
        try:
            if self._react_enabled():
                try:
                    yield from self._react_phase()
                    yield from self._write_and_critique(self._react_draft)
                    return
                except Exception as e:
                    # ReAct 链路失败：清掉半截状态，回退固定 Planner→Executor 流程
                    print("[Agent] ReAct 失败，回退固定流程：", e)
                    self.steps, self.observations = [], []
                    self.plan = None
                    self.trace = []
                    self.state = "init"
                    self.revision_rounds = 0
                    self.draft = ""
            yield from self._run_fixed()
        except Exception as e:
            yield "final", {"plan": _plan_of(self.steps), "answer": "", "error": str(e),
                            "states": self.trace}


def run_plan_events(query, history=None, run_tool=None, plan=None, stream=False):
    """多角色状态机入口：产出 state / step / token / replace / final 事件。

    plan 为空时由 PlannerAgent 现规划（有 API Key 走 LLM，否则规则兜底）；
    plan 非空时直接使用（例如前端先调用 /agent/plan 的可视化计划）。
    """
    yield from AgentStateMachine(
        query, history=history, run_tool=run_tool, plan=plan, stream=stream
    ).run()


def run_plan(query, history=None, run_tool=None, plan=None):
    """同步版本：把 run_plan_events 收集成 (steps, result)。"""
    steps, result = [], {}
    for ev, data in run_plan_events(query, history, run_tool, plan):
        if ev == "step":
            steps.append(data)
        elif ev == "final":
            result = data
    if not steps and result.get("plan"):
        steps = result["plan"]   # 兜底路径的步骤
    return steps, result


def describe_tools():
    """对外工具清单：给 /agent/tools 与前端「能力介绍」用。

    特意不直接返回 TOOLS 本体：module 字段对模型没有意义（schema 里已剔除），
    但对前端有用——回答完之后要提示用户「去哪个模块查看」，
    所以这层投影是给两种消费者各取所需，而不是图省事暴露内部结构。
    """
    return [{"name": t["name"], "module": t["module"], "desc": t["desc"]} for t in TOOLS]
