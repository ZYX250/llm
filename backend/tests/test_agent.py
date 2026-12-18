"""Agent 多角色状态机、Critic 自纠错、token 流式与端点测试（离线，不调 LLM）。"""
import asyncio

import agent
import llm
import main

PLAN = {
    "goal": "对比 BERT 与 Transformer",
    "keywords": ["BERT", "Transformer"],
    "source": "rule",
    "steps": [
        {"id": "step-1", "tool": "rag_qa", "params": {"query": "对比 BERT 与 Transformer"}},
        {"id": "step-2", "tool": "graph_review", "params": {"query": "对比 BERT 与 Transformer"}},
    ],
}


def test_plan_driven_order_and_critic_retry(monkeypatch):
    calls = []

    def fake_tool(tool, query):
        calls.append(tool)
        if tool == "rag_qa":
            return {"answer": "Transformer 使用自注意力。",
                    "sources": [{"title": "Attention", "page": 3, "snippet": "self attention"}]}
        return {"nodes": [{"id": "v1", "title": "Attention"}], "links": []}

    def fake_chat(messages, **kwargs):
        if any(m.get("role") == "assistant" for m in messages):
            return {"content": "Transformer 使用自注意力机制 [1]。"}
        return {"content": "准确率 99.9%"}  # 无引用且数字无出处 → Critic fail → 触发一次重答

    monkeypatch.setattr(llm, "chat_message", fake_chat)
    monkeypatch.setattr(llm, "API_KEY", None)
    # plan=None：PlannerAgent 自己走规则规划（API_KEY 已置空），再执行 → 撰写 → Critic
    events = list(agent.run_plan_events("对比 BERT 与 Transformer", run_tool=fake_tool, plan=None))
    steps = [d for ev, d in events if ev == "step"]
    result = [d for ev, d in events if ev == "final"][-1]
    states = [d for ev, d in events if ev == "state"]

    assert calls == ["rag_qa", "graph_review"]
    assert [s["tool"] for s in steps] == ["rag_qa", "graph_review"]
    assert [s["agent"] for s in states] == [
        "PlannerAgent", "ExecutorAgent", "WriterAgent", "CriticAgent",
        "WriterAgent", "CriticAgent", "AgentStateMachine"]
    assert result["critic"]["status"] == "pass"
    assert result["critic"]["revision_rounds"] == 1
    assert [p["tool"] for p in result["plan"]] == ["rag_qa", "graph_review"]

    # 同一状态机在 stream=True 时产出 token 事件（最终回答 token 级流式）
    def fake_stream(messages, **kwargs):
        yield "Transformer 使用"
        yield "自注意力机制 [1]。"

    monkeypatch.setattr(llm, "stream_chat", fake_stream)
    stream_events = list(agent.run_plan_events(
        "对比 BERT 与 Transformer", run_tool=fake_tool, plan=PLAN, stream=True))
    tokens = "".join(d["delta"] for ev, d in stream_events if ev == "token")
    stream_result = [d for ev, d in stream_events if ev == "final"][-1]
    assert tokens == "Transformer 使用自注意力机制 [1]。"
    assert stream_result["answer"] == tokens
    assert stream_result["critic"]["status"] == "pass"


def test_agent_chat_endpoint_passes_planner_plan(monkeypatch):
    captured = {}

    def fake_run_plan(query, history=None, run_tool=None, plan=None):
        captured["plan"] = plan
        return ([{"tool": "rag_qa", "action": "知识问答"}],
                {"answer": "答案", "plan": [{"step": "步骤1", "tool": "rag_qa", "action": "知识问答"}],
                 "critic": {"status": "pass"}})

    monkeypatch.setattr(main.agent, "run_plan", fake_run_plan)
    monkeypatch.setattr(main, "SESSIONS", {})
    monkeypatch.setattr(main, "_save_sessions", lambda: None)
    r = main.agent_chat(main.AgentBody(query="这篇论文的实验设置是什么", session_id="t1", plan=PLAN))

    assert r["ok"] is True
    assert captured["plan"] is not None
    assert captured["plan"]["steps"][0]["tool"] == "rag_qa"
    assert r["result"]["critic"]["status"] == "pass"
    assert main.SESSIONS["t1"][0]["role"] == "user"


def test_agent_chat_stream_emits_steps_and_done(monkeypatch):
    def fake_events(query, history=None, run_tool=None, plan=None, stream=False):
        yield "state", {"state": "drafting", "agent": "WriterAgent", "reason": "test"}
        yield "step", {"tool": "rag_qa", "action": "知识问答", "round": 1, "planned": True}
        yield "token", {"delta": "ok", "agent": "WriterAgent"}
        yield "final", {"answer": "ok", "plan": [{"step": "步骤1", "tool": "rag_qa", "action": "知识问答"}],
                        "critic": {"status": "pass", "issues": []}}

    monkeypatch.setattr(main.agent, "run_plan_events", fake_events)
    monkeypatch.setattr(main, "SESSIONS", {})
    monkeypatch.setattr(main, "_save_sessions", lambda: None)
    resp = asyncio.run(main.agent_chat_stream(main.AgentBody(query="这篇论文的实验设置是什么", session_id="t2")))

    async def collect():
        out = []
        async for chunk in resp.body_iterator:
            out.append(chunk.decode() if isinstance(chunk, bytes) else chunk)
        return "".join(out)

    body = asyncio.run(collect())
    assert '"state"' in body
    assert '"step"' in body
    assert '"token"' in body
    assert '"done": true' in body
    assert "[DONE]" in body
