"""P2-1 critic 测试（离线确定性）。"""
import critic


def _hit(page, text):
    return {"title": "T", "page": page, "text": text}


def test_pass_when_grounded():
    hits = [_hit(1, "The model achieves 28.4 BLEU.")]
    r = critic.critique("The model achieves 28.4 BLEU [1].", hits)
    assert r["status"] == "pass"


def test_fail_when_citation_out_of_range():
    hits = [_hit(1, "The model achieves 28.4 BLEU.")]
    r = critic.critique("The model achieves 28.4 BLEU [3].", hits)
    assert r["status"] == "fail"
    assert any(i["code"] == "citation_out_of_range" for i in r["issues"])


def test_fail_when_number_not_found():
    hits = [_hit(1, "The model achieves 28.4 BLEU.")]
    r = critic.critique("The model achieves 30.0 BLEU [1].", hits)
    assert r["status"] == "fail"
    assert any(i["code"] == "number_not_found" for i in r["issues"])


def test_warn_when_uncited_claim():
    hits = [_hit(1, "The model achieves 28.4 BLEU.")]
    r = critic.critique("The model is fast and accurate.", hits)
    assert r["status"] == "warn"
    assert any(i["code"] == "uncited_claim" for i in r["issues"])


def test_warn_when_goal_not_addressed():
    hits = [_hit(1, "The model is fast.")]
    plan = {"goal": "对比 BERT 与 Transformer", "keywords": ["bert", "transformer"]}
    r = critic.critique("The model is fast [1].", hits, plan=plan)
    assert r["status"] == "warn"
    assert any(i["code"] == "goal_not_addressed" for i in r["issues"])
