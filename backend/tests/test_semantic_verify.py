"""语义级抗幻觉核验测试（注入 mock judge，全部离线）。"""
import json

import semantic_verify

HITS = [
    {"title": "T1", "page": 1, "text": "The model has 6 layers and 8 heads.", "score": 0.4},
    {"title": "T2", "page": 2, "text": "Training used 8 P100 GPUs for 3.5 days.", "score": 0.3},
]
ANSWER = "The model has 6 layers [1]. Training used 8 P100 GPUs [2]."


def _judge(labels):
    def fake(messages):
        return json.dumps({"verdicts": [
            {"i": i, "label": label, "reason": "test"} for i, label in enumerate(labels, 1)
        ]}, ensure_ascii=False)
    return fake


def test_disabled_skips_without_judge(monkeypatch):
    monkeypatch.setenv("SEMANTIC_VERIFY", "0")
    r = semantic_verify.verify_semantic(ANSWER, HITS)
    assert r["status"] == "skipped"
    assert semantic_verify.enabled() is False


def test_supported_passes():
    r = semantic_verify.verify_semantic(ANSWER, HITS, judge=_judge(["supported", "supported"]))
    assert r["status"] == "pass"
    assert r["ok"] is True
    assert len(r["claims"]) == 2


def test_contradicted_fails_and_merges_refusal():
    r = semantic_verify.verify_semantic(ANSWER, HITS, judge=_judge(["contradicted", "supported"]))
    assert r["status"] == "fail"
    assert r["ok"] is False
    merged = semantic_verify.merge_verdict(
        {"ok": True, "status": "pass", "reason": "numeric checks passed"}, r)
    assert merged["status"] == "fail"
    assert merged["ok"] is False
    assert merged["refusal"] == semantic_verify.SEMANTIC_REFUSAL_TEXT


def test_unsupported_strict_and_non_strict(monkeypatch):
    monkeypatch.setenv("SEMANTIC_STRICT", "1")
    r = semantic_verify.verify_semantic(ANSWER, HITS, judge=_judge(["unsupported", "supported"]))
    assert r["status"] == "fail"
    monkeypatch.setenv("SEMANTIC_STRICT", "0")
    r = semantic_verify.verify_semantic(ANSWER, HITS, judge=_judge(["unsupported", "supported"]))
    assert r["status"] == "warn"
    assert r["ok"] is True


def test_only_cited_sentences_are_checked():
    answer = "The model has 6 layers [1]. General background without a citation."
    claims = semantic_verify._claims(answer, HITS)
    assert len(claims) == 1
    assert claims[0]["citations"] == [1]


def test_malformed_judge_output_degrades_to_skip():
    r = semantic_verify.verify_semantic(ANSWER, HITS, judge=lambda m: "not json")
    assert r["status"] == "skipped"
    assert r["ok"] is True
