"""P2-2 rerank 层测试（离线确定性 + mock cross-encoder API）。"""
import rerank


def _hit(page, text, score):
    return {"page": page, "text": text, "title": "T", "score": score}


def test_empty():
    assert rerank.rerank("q", []) == []


def test_returns_top_n():
    hits = [_hit(1, "a", 0.5), _hit(2, "b", 0.4), _hit(3, "c", 0.3)]
    out = rerank.rerank("x", hits, top_n=2)
    assert len(out) == 2


def test_keyword_overlap_breaks_tie():
    # 相同基础分时，与 query 关键词重叠的 chunk 排前
    hits = [
        _hit(1, "attention mechanism", 0.5),
        _hit(2, "label smoothing", 0.5),
    ]
    out = rerank.rerank("label smoothing", hits, top_n=2)
    assert out[0]["page"] == 2


def test_fallback_when_no_model(monkeypatch):
    monkeypatch.setenv("RERANK_MODEL", "")
    assert rerank.cross_encoder_available() is False


def test_api_rerank_orders_by_relevance(monkeypatch):
    monkeypatch.setenv("RERANK_MODEL", "qwen3-rerank")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    hits = [_hit(1, "a", 0.5), _hit(2, "b", 0.4)]

    class Resp:
        status_code = 200

        def json(self):
            return {"output": {"results": [
                {"index": 1, "relevance_score": 0.9},
                {"index": 0, "relevance_score": 0.2},
            ]}}

    captured = {}

    def fake_post(url, **kwargs):
        captured.update(kwargs)
        return Resp()

    monkeypatch.setattr(rerank.requests, "post", fake_post)
    out = rerank._api_rerank("q", hits, top_n=2)
    assert [h["page"] for h in out] == [2, 1]
    assert out[0]["rerank_score"] == 0.9
    assert out[0]["rerank_model"] == "qwen3-rerank"
    assert captured["json"]["model"] == "qwen3-rerank"
    assert captured["json"]["parameters"]["top_n"] == 2


def test_rerank_falls_back_when_api_errors(monkeypatch):
    monkeypatch.setenv("RERANK_MODEL", "qwen3-rerank")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")

    def boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr(rerank, "_api_rerank", boom)
    hits = [
        _hit(1, "attention mechanism", 0.5),
        _hit(2, "label smoothing", 0.5),
    ]
    out = rerank.rerank("label smoothing", hits, top_n=2)
    assert out[0]["page"] == 2
