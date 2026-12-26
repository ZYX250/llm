"""ReAct / Function Calling 路径测试（离线 mock，不调真实 API）。"""
import agent
import llm


def test_react_function_calling_loop(monkeypatch):
    monkeypatch.setattr(llm, "API_KEY", "test-key")
    calls = []
    turns = {"n": 0}
    choices = []

    def fake_tool(tool, query, args=None):
        calls.append((tool, args or {}))
        if tool == "arxiv_search":
            return {"items": [{"title": "New Paper", "url": "https://arxiv.org/abs/2401.00001"}]}
        if tool == "rag_qa":
            return {"answer": "Transformer 使用自注意力。",
                    "sources": [{"title": "Attention", "page": 3}]}
        return {"note": "noop"}

    def fake_chat_message(messages, **kwargs):
        turns["n"] += 1
        choices.append(kwargs.get("tool_choice"))
        # 必须把 Function Calling tools 传给模型
        assert kwargs.get("tools"), "ReAct 必须传入 tools schema"
        if turns["n"] == 1:
            return {"content": None, "tool_calls": [
                {"id": "call_1", "type": "function",
                 "function": {"name": "arxiv_search",
                              "arguments": '{"query": "self-attention", "max_results": 3}'}},
            ]}
        # 工具结果必须作为 tool 角色回灌给模型，模型据此继续规划
        assert any(m.get("role") == "tool" for m in messages)
        if turns["n"] == 2:
            return {"content": None, "tool_calls": [
                {"id": "call_2", "type": "function",
                 "function": {"name": "rag_qa", "arguments": '{"query": "self-attention"}'}},
            ]}
        return {"content": "Transformer 使用自注意力机制 [2]。"}

    monkeypatch.setattr(llm, "chat_message", fake_chat_message)
    events = list(agent.run_plan_events(
        "帮我检索并总结 self-attention", run_tool=fake_tool, plan=None, stream=True))
    steps = [d for ev, d in events if ev == "step"]
    tokens = "".join(d["delta"] for ev, d in events if ev == "token")
    result = [d for ev, d in events if ev == "final"][-1]

    assert [s["tool"] for s in steps] == ["arxiv_search", "rag_qa"]
    assert calls[0][1].get("max_results") == 3
    assert result["plan_source"] == "react"
    assert result["answer"] == "Transformer 使用自注意力机制 [2]。"
    assert tokens == result["answer"]
    assert result["critic"]["status"] in ("pass", "warn")
    assert turns["n"] == 3   # 两轮工具调用 + 一轮收敛回答
    assert choices[0] == "required"      # 研究类请求首轮强制至少调用一个工具
    assert choices[1:] == ["auto", "auto"]


def test_react_disabled_without_api_key(monkeypatch):
    """无 API Key 时走固定规划路径（兼容离线/CI），不进入 ReAct 循环。"""
    monkeypatch.setattr(llm, "API_KEY", None)
    events = list(agent.run_plan_events(
        "你好", run_tool=lambda tool, q: {"note": "ok"}, plan=None))
    result = [d for ev, d in events if ev == "final"][-1]
    assert result.get("plan_source") != "react"


def test_tool_call_arguments_are_parsed(monkeypatch):
    monkeypatch.setattr(llm, "API_KEY", "test-key")
    got = {}

    def fake_tool(tool, query, args=None):
        got.update(tool=tool, query=query, args=args or {})
        return {"note": "done"}

    def fake_chat_message(messages, **kwargs):
        if not any(m.get("role") == "tool" for m in messages):
            return {"content": None, "tool_calls": [
                {"id": "c1", "type": "function",
                 "function": {"name": "rag_qa",
                              "arguments": '{"query": "beta1 是多少", "paper_ids": ["p1"], "top_k": 3}'}},
            ]}
        return {"content": "证据不足 [1]。"}

    monkeypatch.setattr(llm, "chat_message", fake_chat_message)
    list(agent.run_plan_events("beta1", run_tool=fake_tool, plan=None))
    assert got["tool"] == "rag_qa"
    assert got["args"]["paper_ids"] == ["p1"]
    assert got["args"]["top_k"] == 3
