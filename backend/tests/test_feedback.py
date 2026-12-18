"""P1-4 反馈持久化测试（tmp_path，不污染真实数据）。"""
import feedback


def test_record_and_score(tmp_path):
    p = str(tmp_path / "fb.jsonl")
    feedback.record_feedback("1706.03762", 1, "可复现", path=p)
    feedback.record_feedback("2201.00978", -1, "无代码", path=p)
    assert feedback.score_for("1706.03762", path=p) == 1
    assert feedback.score_for("2201.00978", path=p) == -1
    assert feedback.score_for("unknown", path=p) == 0


def test_idempotent_overwrite(tmp_path):
    p = str(tmp_path / "fb.jsonl")
    feedback.record_feedback("x", 1, path=p)
    feedback.record_feedback("x", -1, path=p)
    rows = feedback.load_feedback(p)
    assert len(rows) == 1
    assert rows["x"]["value"] == -1


def test_summary(tmp_path):
    p = str(tmp_path / "fb.jsonl")
    feedback.record_feedback("a", 1, path=p)
    feedback.record_feedback("b", -1, path=p)
    feedback.record_feedback("c", 1, path=p)
    s = feedback.summary(p)
    assert s == {"likes": 2, "dislikes": 1, "total": 3}
