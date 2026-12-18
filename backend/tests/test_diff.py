"""P1-1 版本 diff 测试（离线，无需 LLM）。"""
import os

import pytest

import diff_engine
import pdf_parser

HERE = os.path.dirname(os.path.abspath(__file__))


def _pdf(name, pid):
    """优先使用仓库 pdf/ 下的官方测试集（CI 自带），缺失时回退 backend/papers。"""
    cands = [os.path.join(HERE, "..", "..", "pdf", name),
             os.path.join(HERE, "..", "papers", pid, name)]
    return next((p for p in cands if os.path.exists(p)), cands[0])


V1 = _pdf("1706.03762v1.pdf", "eb4e4de195")
V7 = _pdf("1706.03762v7.pdf", "6ac088d680")


@pytest.fixture(scope="module")
def parses():
    if not (os.path.exists(V1) and os.path.exists(V7)):
        pytest.skip("测试 PDF 不存在")
    return pdf_parser.parse_pdf(V1), pdf_parser.parse_pdf(V7)


def test_self_diff_is_empty(parses):
    p1, _ = parses
    d = diff_engine.diff_papers(p1, p1)
    assert d["stats"]["abstract_changes"] == 0
    assert d["stats"]["body_changes"] == 0
    assert d["stats"]["refs_added"] == 0 and d["stats"]["refs_removed"] == 0


def test_abstract_captures_bleu_change(parses):
    p1, p7 = parses
    d = diff_engine.diff_papers(p1, p7)
    texts = [(c["before"], c["after"]) for c in d["abstract_changes"]]
    assert any("41.0" in b and "41.8" in a for b, a in texts), "摘要应捕获 41.0→41.8"


def test_refs_net_plus_four(parses):
    p1, p7 = parses
    d = diff_engine.diff_papers(p1, p7)
    # v1=36, v7=40；净增 4（新增 6、删除 2）
    assert d["stats"]["refs_before"] == 36
    assert d["stats"]["refs_after"] == 40
    assert d["stats"]["refs_added"] - d["stats"]["refs_removed"] == 4


def test_diff_structure(parses):
    p1, p7 = parses
    d = diff_engine.diff_papers(p1, p7)
    assert set(d) == {"stats", "abstract_changes", "body_changes", "refs_added", "refs_removed"}
    for c in d["abstract_changes"] + d["body_changes"]:
        assert c["type"] in ("added", "removed", "modified")
        assert isinstance(c["before"], str) and isinstance(c["after"], str)
