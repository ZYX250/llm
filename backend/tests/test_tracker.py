"""arXiv 定时追踪（离线注入 searcher）。"""
import tracker


def test_tracking_refresh_and_dedup(tmp_path):
    tracker.set_tracker_dir(tmp_path)
    r = tracker.add_topic("attention", "transformer attention")
    assert r["ok"]
    assert tracker.add_topic("dup", "transformer attention")["ok"] is False

    items = [
        {"title": "P1", "url": "https://arxiv.org/abs/2401.00001"},
        {"title": "P2", "url": "https://arxiv.org/abs/2401.00002"},
    ]
    calls = []

    def fake_search(q, max_results=5, sort_by="submittedDate"):
        calls.append((q, sort_by))
        return list(items)

    out = tracker.refresh(searcher=fake_search, sort_by="submittedDate")
    assert out["ok"] and len(out["new_items"]) == 2
    assert calls[0][1] == "submittedDate"
    # 第二次刷新同样结果不应重复收录
    out2 = tracker.refresh(searcher=fake_search)
    assert out2["new_items"] == []
    assert tracker.remove_topic("0")["ok"]


def test_tracking_no_topics(tmp_path):
    tracker.set_tracker_dir(tmp_path)
    out = tracker.refresh(searcher=lambda *a, **k: [])
    assert out["ok"] and out["new_items"] == []
