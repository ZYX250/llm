"""P2-2 rerank 层测试（离线确定性）。"""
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


def test_fallback_when_no_model():
    assert rerank.cross_encoder_available() is False
