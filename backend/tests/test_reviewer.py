"""评审只读模式：令牌鉴权与四个 /reviewer/* 端点的返回形状（离线）。"""
import pytest

import main


def test_reviewer_disabled_returns_503(monkeypatch):
    monkeypatch.setattr(main, "REVIEWER_TOKEN", "")
    with pytest.raises(main.HTTPException) as ei:
        main.require_reviewer(token="anything")
    assert ei.value.status_code == 503


def test_reviewer_token_check(monkeypatch):
    monkeypatch.setattr(main, "REVIEWER_TOKEN", "tok")
    with pytest.raises(main.HTTPException) as ei:
        main.require_reviewer(token="bad")
    assert ei.value.status_code == 403
    assert main.require_reviewer(token="tok") is None


def test_reviewer_info_shape(monkeypatch):
    monkeypatch.setattr(main, "REVIEWER_TOKEN", "tok")
    monkeypatch.setattr(main, "papers_meta", {"p1": {"title": "T1"}})
    monkeypatch.setattr(main.vs, "_flat", [1, 2, 3])
    monkeypatch.setattr(main.vs, "_dense", None)
    monkeypatch.setattr(main.vs, "papers", {"p1": {"title": "T1", "chunks": ["c1", "c2"]}})
    r = main.reviewer_info(None)
    assert r["ok"] is True
    assert r["papers"] == 1 and r["chunks"] == 3
    assert r["rrf_k"] == main.vectorstore.RRF_K
    assert r["library"][0]["chunks"] == 2
    assert "verify_policy" in r


def test_reviewer_search_shape(monkeypatch):
    monkeypatch.setattr(main, "REVIEWER_TOKEN", "tok")
    monkeypatch.setattr(main.vs, "search", lambda q, top_k=6: [
        {"title": "T1", "page": 2, "score": 0.42, "text": "hello world"}])
    r = main.reviewer_search("q", top_k=3, _ok=None)
    assert r["ok"] is True
    assert r["query"] == "q"
    assert r["hits"][0]["page"] == 2


def test_reviewer_qa_shape(monkeypatch):
    monkeypatch.setattr(main, "REVIEWER_TOKEN", "tok")
    hits = [{"title": "T1", "page": 2, "score": 0.5, "text": "accuracy is 82.0"}]
    monkeypatch.setattr(main, "_expand_retrieval", lambda q, scope=None, top_k=6: hits)
    monkeypatch.setattr(main.llm, "chat", lambda *a, **k: "acc 82.0 [1]")
    r = main.reviewer_qa("accuracy?", _ok=None)
    assert r["ok"] is True
    assert r["raw_answer"] == "acc 82.0 [1]"
    assert r["verify"]["status"] == "pass"
    assert r["hits"][0]["page"] == 2


def test_reviewer_graph_shape(monkeypatch):
    monkeypatch.setattr(main, "REVIEWER_TOKEN", "tok")
    fake = {"nodes": [{"id": "a", "title": "T1"}], "links": [], "stats": {"n_papers": 1}}
    monkeypatch.setattr(main, "get_graph", lambda: fake)
    r = main.reviewer_graph(None)
    assert r["ok"] is True
    assert r["n_nodes"] == 1
    assert r["stats"] == {"n_papers": 1}
