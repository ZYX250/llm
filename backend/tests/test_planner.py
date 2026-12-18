"""P2-1 planner 测试（离线规则路径）。"""
import pytest

import llm
import planner


@pytest.fixture(autouse=True)
def _offline_rule_path(monkeypatch):
    """固定测试走规则路径：否则开发者本地 .env 有 Key 时，
    make_plan 会切到 LLM 路径，断言随环境漂移（CI 通过、本地失败）。
    """
    monkeypatch.setattr(llm, "API_KEY", None)


def test_compare_intent_is_multistep():
    p = planner.make_plan("对比 BERT 与 Transformer 的继承关系")
    tools = [s["tool"] for s in p["steps"]]
    assert "rag_qa" in tools and "graph_review" in tools
    assert p["source"] == "rule"


def test_summary_intent():
    p = planner.make_plan("帮我写一篇领域综述")
    assert [s["tool"] for s in p["steps"]] == ["graph_review"]


def test_translate_intent():
    p = planner.make_plan("翻译这段英文")
    assert p["steps"][0]["tool"] == "read_translate"


def test_default_rag():
    p = planner.make_plan("这篇论文的实验设置是什么")
    assert p["steps"][0]["tool"] == "rag_qa"


def test_steps_have_params():
    p = planner.make_plan("对比 BERT 与 Transformer")
    for s in p["steps"]:
        assert s["id"].startswith("step-")
        assert "params" in s and "query" in s["params"]
        assert s["tool"] in [t["name"] for t in planner.TOOL_SPECS]


def test_llm_steps_fill_missing_params(monkeypatch):
    """LLM 返回缺少 params/query 时，规划结果也必须补齐契约字段。"""
    monkeypatch.setattr(llm, "API_KEY", "test-key")
    monkeypatch.setattr(
        llm, "chat",
        lambda *a, **k: '{"steps":[{"tool":"rag_qa","params":{}},{"tool":"graph_review"}]}',
    )
    p = planner.make_plan("对比 BERT 与 Transformer")
    assert p["source"] == "llm"
    assert len(p["steps"]) == 2
    for s in p["steps"]:
        assert s["params"].get("query") == "对比 BERT 与 Transformer"
        assert s["why"]


def test_keywords():
    p = planner.make_plan("对比 BERT 与 Transformer 的注意力机制")
    kw = p["keywords"]
    assert "bert" in kw and "transformer" in kw
