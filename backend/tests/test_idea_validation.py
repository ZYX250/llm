"""Future Work 旧 idea 程序化校验（mock 检索与 embedding）。"""
import idea_validation

IDEA = {
    "text": "We plan to extend the method to multimodal document understanding.",
    "keywords": ["multimodal", "document", "understanding"],
}


def _search_returning(items):
    def fake_search(q, max_results=5, sort_by="submittedDate"):
        return list(items)
    return fake_search


def test_validate_idea_embedding_solved():
    items = [{
        "title": "Multimodal Document Understanding", "abstract": "We extend ...",
        "url": "u", "published": "2025-01-01T00:00:00Z", "authors": ["A"],
    }]
    r = idea_validation.validate_idea(
        IDEA, source_title="Old", source_year="2023",
        searcher=_search_returning(items),
        embed_fn=lambda texts: [[1.0, 0.0, 0.0] for _ in texts],
    )
    assert r["status"] == "可能已被解决"
    assert r["method"] == "embedding"
    assert r["max_similarity"] == 1.0
    assert r["candidates"][0]["title"] == "Multimodal Document Understanding"


def test_validate_idea_date_filter():
    items = [{
        "title": "Old Candidate", "abstract": "same", "url": "u",
        "published": "2020-01-01T00:00:00Z",
    }]
    r = idea_validation.validate_idea(
        IDEA, source_year="2023",
        searcher=_search_returning(items), embed_fn=None,
    )
    assert r["status"] == "仍开放"
    assert r["candidates"] == []
    assert r["date_filter"] is True


def test_validate_idea_lexical_open():
    items = [{
        "title": "Quantum Optics Benchmarks", "abstract": "unrelated physics",
        "url": "u", "published": "2025-01-01T00:00:00Z",
    }]
    r = idea_validation.validate_idea(
        IDEA, source_year="2023",
        searcher=_search_returning(items), embed_fn=None,
    )
    assert r["status"] == "仍开放"
    assert r["method"] == "lexical"


def test_validate_idea_search_failure():
    def boom(*a, **k):
        raise RuntimeError("network down")

    r = idea_validation.validate_idea(IDEA, source_year="2023", searcher=boom)
    assert r["status"] == "待人工确认"
    assert "network down" in r["reason"]
