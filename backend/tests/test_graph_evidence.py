"""P1-3 图谱 evidence 与节点元数据测试（合成语料，离线）。"""
import graph_engine


def _paper(pid, title, refs=None, filename="", year="", venue="", authors=""):
    return {"id": pid, "title": title, "filename": filename,
            "references": refs or [], "year": year, "venue": venue, "authors": authors}


def test_cite_edge_carries_evidence():
    c = _paper("c", "Long Short Term Memory Networks", year="1997", venue="Neural Computation")
    a = _paper("a", "Attention Mechanisms for Translation",
               refs=[{"text": "Hochreiter. Long Short Term Memory Networks. 1997."}])
    b = _paper("b", "Recurrent Neural Networks for Language",
               refs=[{"text": "Long Short Term Memory Networks"}])
    g = graph_engine.build_graph([a, b, c])
    cite_edges = [l for l in g["links"] if l["type"] == "cites"]
    assert len(cite_edges) == 2
    for e in cite_edges:
        assert e["evidence"]["matched_title"] == "Long Short Term Memory Networks"
    # 被引最多的 C 应是基石（PageRank 最高）
    assert g["cornerstone"][0]["id"] == "c"


def test_version_edge_carries_evidence():
    v1 = _paper("v1", "Attention Is All You Need", filename="1706.03762v1.pdf")
    v7 = _paper("v7", "Attention Is All You Need", filename="1706.03762v7.pdf")
    g = graph_engine.build_graph([v1, v7])
    ver = [l for l in g["links"] if l["type"] == "version"]
    assert len(ver) == 1
    assert ver[0]["evidence"]["arxiv_id"] == "1706.03762"
    assert ver[0]["evidence"]["basis"] == "arxiv_id"


def test_nodes_carry_meta():
    c = _paper("c", "Long Short Term Memory Networks", year="1997", venue="Neural Computation",
               authors="Hochreiter")
    g = graph_engine.build_graph([c])
    node = g["nodes"][0]
    assert node["year"] == "1997"
    assert node["venue"] == "Neural Computation"
    assert node["authors"] == "Hochreiter"
