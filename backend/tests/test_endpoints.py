"""新增端点处理函数直测（离线，monkeypatch 全局状态）。"""
import os

import pytest

import main
from main import FeedbackBody, RoadmapBody, SummaryBody, VersionBody

V7 = os.path.join(os.path.dirname(__file__), "..", "..", "pdf", "1706.03762v7.pdf")
if not os.path.exists(V7):
    V7 = os.path.join(os.path.dirname(__file__), "..", "papers", "6ac088d680", "1706.03762v7.pdf")


def test_agent_plan_returns_steps():
    r = main.agent_plan("对比 BERT 与 Transformer 的继承关系")
    assert r["ok"] is True
    tools = [s["tool"] for s in r["plan"]["steps"]]
    assert "rag_qa" in tools and "graph_review" in tools


def test_agent_plan_empty_query():
    r = main.agent_plan("")
    assert r["ok"] is False


def test_paper_file_missing(monkeypatch):
    monkeypatch.setattr(main, "papers_meta", {})
    resp = main.paper_file("nope")
    assert resp.status_code == 404


@pytest.mark.skipif(not os.path.exists(V7), reason="测试 PDF 不存在")
def test_paper_file_ok(monkeypatch):
    monkeypatch.setattr(main, "papers_meta", {"p1": {"path": V7, "filename": "x.pdf"}})
    resp = main.paper_file("p1")
    assert resp.status_code == 200
    assert resp.media_type == "application/pdf"


def test_paper_diff_missing(monkeypatch):
    monkeypatch.setattr(main, "CACHE", {})
    resp = main.paper_diff("a", "b")
    assert resp.status_code == 404


def test_future_work_missing(monkeypatch):
    monkeypatch.setattr(main, "CACHE", {})
    resp = main.paper_future_work("a")
    assert resp.status_code == 404


def test_set_version_keep(monkeypatch):
    monkeypatch.setattr(main, "papers_meta", {"a": {"id": "a"}, "b": {"id": "b"}})
    monkeypatch.setattr(main, "_save_meta", lambda: None)
    r = main.set_version("a", VersionBody(action="keep", other_id="b"))
    assert r["ok"] is True
    assert main.papers_meta["a"]["active"] is True
    assert main.papers_meta["b"]["active"] is False
    assert main.papers_meta["b"]["superseded_by"] == "a"


def test_feedback_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setattr(main.feedback, "DEFAULT_PATH", str(tmp_path / "fb.jsonl"))
    r = main.post_feedback(FeedbackBody(target="1706.03762", value=1, reason="可复现"))
    assert r["ok"] is True
    assert r["summary"]["likes"] == 1
    g = main.get_feedback()
    assert g["summary"]["likes"] == 1


@pytest.mark.skipif(not os.path.exists(V7), reason="测试 PDF 不存在")
def test_future_scan_endpoint(monkeypatch):
    import pdf_parser
    parse = pdf_parser.parse_pdf(V7)
    monkeypatch.setattr(main, "CACHE", {"p1": parse})
    monkeypatch.setattr(main, "papers_meta", {"p1": {"title": "Attention Is All You Need"}})
    r = main.future_scan(SummaryBody(scope=["p1"]))
    assert r["ok"] is True
    assert r["stats"]["n_ideas"] >= 1
    assert r["ideas"][0]["doc_title"] == "Attention Is All You Need"


@pytest.mark.skipif(not os.path.exists(V7), reason="测试 PDF 不存在")
def test_graph_summary_uses_extracted_future_work(monkeypatch):
    import pdf_parser
    parse = pdf_parser.parse_pdf(V7)
    monkeypatch.setattr(main, "CACHE", {"p1": parse})
    monkeypatch.setattr(main, "papers_meta", {"p1": {"title": "Attention Is All You Need"}})
    captured = {}

    def fake_summary(t):
        captured["summary"] = t
        return "综述"

    def fake_future(t):
        captured["future"] = t
        return "未来方向"

    monkeypatch.setattr(main.llm, "write_summary", fake_summary)
    monkeypatch.setattr(main.llm, "future_ideas", fake_future)
    r = main.graph_summary(SummaryBody(scope=["p1"]))
    assert r["ok"] is True
    # 未来方向 prompt 应包含「未来工作」与抽取的 idea 关键词，而非只有摘要
    assert "未来工作" in captured["future"]
    assert "extend" in captured["future"].lower() or "modalities" in captured["future"].lower()


def test_roadmap_empty(monkeypatch):
    monkeypatch.setattr(main, "papers_meta", {})
    monkeypatch.setattr(main, "CACHE", {})
    r = main.research_roadmap(RoadmapBody())
    assert r["ok"] is False


def test_roadmap_with_papers(monkeypatch):
    monkeypatch.setattr(main, "papers_meta", {"p1": {"title": "T1"}})
    monkeypatch.setattr(main, "CACHE", {"p1": {"meta": {"abstract": "A"}}})
    monkeypatch.setattr(main, "get_graph", lambda: {"cornerstone": [{"title": "T1"}]})
    monkeypatch.setattr(main.llm, "chat", lambda *a, **k: "路线图")
    r = main.research_roadmap(RoadmapBody(scope=["p1"]))
    assert r["ok"] is True
    assert r["roadmap"] == "路线图"


def test_future_solve_or_fallback(monkeypatch):
    calls = []

    def fake_search(q, max_results=10, sort_by="relevance"):
        calls.append(q)
        if " AND " in q:
            return []
        return [{
            "title": "Multimodal Transformer", "url": "u", "published": "2025-01-01",
            "authors": ["A"], "reproducible": True,
        }]

    monkeypatch.setattr(main.arxiv_engine, "search", fake_search)
    r = main.future_solve(main.SolveBody(
        text="We plan to extend the Transformer to problems involving input and output modalities other than text.",
        keywords=["plan", "extend", "transformer", "problems", "involving", "input", "output", "modalities"],
        max_results=3,
    ))
    assert r["ok"] is True
    assert r["candidates"][0]["title"] == "Multimodal Transformer"
    assert " AND " in calls[0] and " OR " in r["query"]


def test_verify_answer_full_merges_semantic_fail(monkeypatch):
    hits = [{"title": "T", "page": 1, "text": "The Transformer has 6 layers.", "score": 0.5}]
    monkeypatch.setattr(
        main.semantic_verify, "verify_semantic",
        lambda answer, hs: {"status": "fail", "ok": False, "reason": "语义矛盾", "claims": []},
    )
    v = main._verify_answer_full("Transformer 由 6 层构成 [1]。", hits)
    assert v["status"] == "fail"
    assert v["ok"] is False
    assert v["refusal"]
    assert v["semantic"]["status"] == "fail"
