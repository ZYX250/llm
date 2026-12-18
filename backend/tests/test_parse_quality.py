"""P0-6 解析质量回归测试。

覆盖：标题树（outline）、作者/机构/邮箱、摘要截断、表格假阳性过滤、
图表/图注抽取、单栏阅读顺序不误判双栏、统一 paper.json 结构。

优先使用仓库 pdf/ 下的官方测试 PDF，缺失时回退 backend/papers；仍缺失时自动 skip。
"""
import os

import pytest

import pdf_parser

HERE = os.path.dirname(os.path.abspath(__file__))


def _pdf(name, pid):
    cands = [os.path.join(HERE, "..", "..", "pdf", name),
             os.path.join(HERE, "..", "papers", pid, name)]
    return next((p for p in cands if os.path.exists(p)), cands[0])


V1 = _pdf("1706.03762v1.pdf", "eb4e4de195")
V7 = _pdf("1706.03762v7.pdf", "6ac088d680")


def _parse(path):
    return pdf_parser.parse_pdf(path)


@pytest.mark.skipif(not os.path.exists(V7), reason="v7 PDF 不存在")
def test_headings_from_outline():
    r = _parse(V7)
    heads = r["headings"]
    assert 20 <= len(heads) <= 30, f"标题树数量异常：{len(heads)}"
    titles = [h["title"].lower() for h in heads]
    assert "introduction" in titles
    assert "background" in titles
    assert "model architecture" in titles
    assert "scaled dot-product attention" in titles
    # 无版权/页眉噪声
    assert all("provided proper" not in h["title"].lower() for h in heads)
    assert all("reproduce the tables" not in h["title"].lower() for h in heads)
    # 层级：应有 H1/H2/H3，且 H3 数量 > 0
    lv = [h["level"] for h in heads]
    assert max(lv) == 3 and min(lv) == 1
    assert lv.count(3) >= 3
    # 编号与层级一致：3.2.1 属于 3.2 属于 3
    nums = {h["number"]: h for h in heads}
    assert "3.2.1" in nums and nums["3.2.1"]["level"] == 3
    assert nums["3.2.1"]["parent_id"] == nums["3.2"]["id"]
    assert nums["3.2"]["parent_id"] == nums["3"]["id"]


@pytest.mark.skipif(not os.path.exists(V7), reason="v7 PDF 不存在")
def test_authors_extracted():
    r = _parse(V7)
    al = r["meta"]["authors_list"]
    assert len(al) == 8, f"作者数量应为 8，实际 {len(al)}"
    assert al[0]["name"] == "Ashish Vaswani"
    names = [a["name"] for a in al]
    assert "Noam Shazeer" in names and "Łukasz Kaiser" in names
    assert any("Google" in (a["affiliation"] or "") for a in al)
    assert any("toronto" in (a["email"] or "") for a in al)
    # meta.authors 字符串向后兼容
    assert r["meta"]["authors"] == ", ".join(names)


@pytest.mark.skipif(not os.path.exists(V7), reason="v7 PDF 不存在")
def test_abstract_no_footnote():
    r = _parse(V7)
    ab = r["meta"]["abstract"]
    assert len(ab) > 500
    assert len(ab) < 2500, f"摘要疑似混入正文：{len(ab)} 字"
    for marker in ("∗Equal contribution", "†Work performed", "31st Conference",
                   "Recurrent models typically", "1 Introduction"):
        assert marker not in ab, f"摘要含噪声/正文：{marker}"


@pytest.mark.skipif(not os.path.exists(V7), reason="v7 PDF 不存在")
def test_tables_filtered():
    r = _parse(V7)
    assert len(r["tables"]) == 2
    for t in r["tables"]:
        assert max(len(row) for row in t["data"]) <= 15
    # 假阳性应被记录在 warnings 里
    warn = " ".join(r["parse_stats"]["warnings"]).lower()
    assert "假阳性" in warn or "39" in warn or "列数" in warn


@pytest.mark.skipif(not os.path.exists(V7), reason="v7 PDF 不存在")
def test_figures_and_images():
    r = _parse(V7)
    assert len(r["figures"]) >= 4, f"图注抽取不足：{len(r['figures'])}"
    nums = {f["number"] for f in r["figures"]}
    assert {"1", "2", "3", "4", "5"} <= nums
    assert len(r["images"]) >= 1
    assert len(r["table_captions"]) >= 2


@pytest.mark.skipif(not os.path.exists(V7), reason="v7 PDF 不存在")
def test_single_column_not_misdetected():
    r = _parse(V7)
    types = {p["type"] for p in r["layout"]}
    # 主用例是单栏：不允许出现 double
    assert "double" not in types, f"单栏论文被误判双栏：{types}"


@pytest.mark.skipif(not os.path.exists(V7), reason="v7 PDF 不存在")
def test_paper_schema():
    r = _parse(V7)
    paper = pdf_parser.build_paper_schema(V7, r)
    assert paper["doc_id"]
    assert paper["version"] == "7"
    assert paper["meta"]["title"] == "Attention Is All You Need"
    assert isinstance(paper["meta"]["authors"], list) and paper["meta"]["authors"]
    assert paper["headings"] and paper["references"] and paper["chunks"]
    assert paper["figures"] and paper["tables"]
    # 关键字段类型
    assert isinstance(paper["page_count"], int)
    assert isinstance(paper["meta"]["abstract"], str)


@pytest.mark.skipif(not (os.path.exists(V1) and os.path.exists(V7)), reason="PDF 不存在")
def test_v1_v7_headings_same_structure():
    r1, r7 = _parse(V1), _parse(V7)
    assert len(r1["headings"]) == len(r7["headings"]) == 22
    assert [h["title"] for h in r1["headings"]] == [h["title"] for h in r7["headings"]]
    # 版本页码不同（v1 Introduction 在 p1，v7 在 p2）
    intro1 = next(h for h in r1["headings"] if h["title"] == "Introduction")
    intro7 = next(h for h in r7["headings"] if h["title"] == "Introduction")
    assert intro1["page"] != intro7["page"]
