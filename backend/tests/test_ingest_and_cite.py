"""自动入库与正文引用定位（离线，不下载真实 PDF）。"""
import main


def test_extract_arxiv_ids():
    ids = main._extract_arxiv_ids(["arXiv:1706.03762v7", "no id", "in 2301.00001"])
    assert ids == ["1706.03762", "2301.00001"]


def test_ingest_impl_ingests(monkeypatch):
    started = []

    def fake_start(aid, title=""):
        started.append((aid, title))
        return {"ok": True, "id": "p" + aid, "arxiv_id": aid}

    monkeypatch.setattr(main, "_start_arxiv_ingest", fake_start)
    r = main._ingest_impl(query="arXiv:1706.03762", max_results=3)
    assert r["ok"] and len(r["ingested"]) == 1
    assert started[0][0] == "1706.03762"


def test_ingest_endpoint_with_paper_id(monkeypatch):
    monkeypatch.setattr(main, "CACHE", {
        "p1": {"references": [{"idx": "1", "text": "Ref arXiv:1706.03762"}], "meta": {}},
    })
    captured = {}

    def fake_ingest(query="", references=None, max_results=3):
        captured.update(query=query, references=references or [])
        return {"ok": True}

    monkeypatch.setattr(main, "_ingest_impl", fake_ingest)
    r = main.ingest_arxiv(main.IngestBody(paper_id="p1", max_results=2))
    assert r["ok"]
    assert captured["query"] == ""
    assert "1706.03762" in " ".join(captured["references"])


def test_cite_occurrences(monkeypatch):
    parse = {
        "references": [{"idx": "3", "text": "Ref Three"}],
        "chunks": [
            {"page": 1, "text": "intro no cite"},
            {"page": 2, "text": "we use method [3] here"},
            {"page": 4, "text": "again [3]"},
        ],
        "meta": {},
    }
    monkeypatch.setattr(main, "CACHE", {"p1": parse})
    r = main.cite_occurrences("p1", 3)
    assert r["ok"] and r["reference"]["text"] == "Ref Three"
    assert [o["page"] for o in r["occurrences"]] == [2, 4]
    assert main.cite_occurrences("nope", 1).status_code == 404
