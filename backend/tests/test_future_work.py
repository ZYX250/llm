"""P1-2 Future Work 抽取测试（离线）。"""
import os

import pytest

import future_work
import pdf_parser

HERE = os.path.dirname(os.path.abspath(__file__))
V7 = os.path.join(HERE, "..", "..", "pdf", "1706.03762v7.pdf")
if not os.path.exists(V7):
    V7 = os.path.join(HERE, "..", "papers", "6ac088d680", "1706.03762v7.pdf")


@pytest.fixture(scope="module")
def parse():
    if not os.path.exists(V7):
        pytest.skip("测试 PDF 不存在")
    return pdf_parser.parse_pdf(V7)


def test_extract_future_work(parse):
    ideas = future_work.extract_future_work(parse)
    assert len(ideas) >= 1, "结论里应有 future work 句子"
    joined = " ".join(i["text"].lower() for i in ideas)
    # Attention 结论的经典 future work：扩展到图像/音频/视频等其他模态
    assert "extend" in joined and ("image" in joined or "audio" in joined or "video" in joined)
    for i in ideas:
        assert i["idea_id"].startswith("idea-")
        assert i["status"] == "仍开放"
        assert isinstance(i["keywords"], list)
        assert i["text"]


def test_atomic_split(parse):
    ideas = future_work.extract_future_work(parse)
    # 原句含并列「extend ... and ... investigate」，应至少拆成两条可检验主张
    assert len(ideas) >= 2


def test_category(parse):
    ideas = future_work.extract_future_work(parse)
    cats = [i["category"] for i in ideas]
    # 「extend ... other modalities」应判为应用类，而不是「其他」
    assert "应用" in cats
    assert "其他" not in cats


def test_scan_library(parse):
    res = future_work.scan_library({"v7": parse})
    assert res["stats"]["n_ideas"] >= 2
    assert all(i["doc_id"] == "v7" for i in res["ideas"])
    assert res["stats"]["by_category"]["应用"] >= 1
