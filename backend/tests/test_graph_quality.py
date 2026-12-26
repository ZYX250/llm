"""引用含金量过滤：应付式引用不建边，实质引用保留并标注质量。"""
import graph_engine


def test_perfunctory_citation_filtered_and_core_kept():
    papers = [
        {
            "id": "a", "title": "Source Paper",
            "references": [
                {"idx": "1", "text": "Cited One: Attention Mechanism"},
                {"idx": "2", "text": "Perfunctory Two: Random Survey"},
            ],
            "full_text": (
                "Abstract\nWe build on [1] and use the attention mechanism [1] in our method.\n"
                "References\n[1] Cited One: Attention Mechanism\n[2] Perfunctory Two: Random Survey"
            ),
        },
        {"id": "b", "title": "Cited One Attention Mechanism", "references": [], "full_text": ""},
        {"id": "c", "title": "Perfunctory Two Random Survey", "references": [], "full_text": ""},
    ]
    g = graph_engine.build_graph(papers)
    edges = {(l["source"], l["target"]) for l in g["links"] if l["type"] == "cites"}
    assert ("a", "b") in edges
    assert ("a", "c") not in edges           # 只在参考文献列表出现 → 被剔除
    assert g["stats"]["n_perfunctory"] == 1
    q = next(l["quality"] for l in g["links"]
             if l["source"] == "a" and l["target"] == "b")
    assert q["level"] == "core"
    assert q["body_mentions"] >= 2


def test_no_full_text_keeps_edge_unknown_quality():
    papers = [
        {"id": "a", "title": "Source",
         "references": [{"idx": "1", "text": "Cited One: Attention Mechanism"}],
         "full_text": ""},
        {"id": "b", "title": "Cited One Attention Mechanism", "references": []},
    ]
    g = graph_engine.build_graph(papers)
    assert g["stats"]["n_cites"] == 1
    q = g["links"][0]["quality"]
    assert q["level"] == "unknown"
    assert q["filtered"] is False
