"""CSV → pgfplots/TikZ 导出测试（离线，不调用大模型）。"""
import asyncio
import io

import pytest
from starlette.datastructures import UploadFile

import main
import viz_engine

CSV = "model,bleu_score\nBaseline,25.8\nOurs,28.4\n"


def test_make_tikz_line():
    s = viz_engine.make_tikz(CSV)
    assert "\\begin{tikzpicture}" in s
    assert "\\begin{axis}[" in s
    assert "\\addplot[mark=*,blue,thick] coordinates {" in s
    assert "(Baseline,25.8)" in s and "(Ours,28.4)" in s
    assert s.strip().endswith("\\end{figure}")


def test_make_tikz_bar():
    s = viz_engine.make_tikz(CSV, kind="bar")
    assert "ybar" in s
    assert "\\addplot[ybar,fill=blue!40]" in s


def test_make_tikz_escapes_latex_specials():
    s = viz_engine.make_tikz("method_50%,acc\nA_B,1\nC,2\n")
    assert r"method\_50\%" in s        # 列名中的 _ 与 % 必须转义
    assert "A\\_B" in s                # 类别坐标同理
    assert "(C,2)" in s


def test_make_tikz_groups_labels_with_comma():
    s = viz_engine.make_tikz('model,bleu\n"Smith, J.",25.8\nOurs,28.4\n')
    assert "symbolic x coords={{Smith, J.},Ours}" in s
    assert "({Smith, J.},25.8)" in s


def test_make_tikz_rejects_missing_numeric_column():
    with pytest.raises(ValueError):
        viz_engine.make_tikz("name,note\nA,x\nB,y\n")


def test_viz_csv_tikz_branch_is_offline(monkeypatch):
    """tikz 分支应返回脚本而非位图，且不触发 Figure Caption 的 LLM 调用。"""
    def _no_llm(*_a, **_k):
        pytest.fail("tikz 分支不应调用大模型")

    monkeypatch.setattr(main.viz_engine, "make_caption", _no_llm)
    uf = UploadFile(file=io.BytesIO(CSV.encode("utf-8")), filename="d.csv")
    r = asyncio.run(main.viz_csv(file=uf, kind="tikz", x_col="", y_col="", style="line"))
    assert r["ok"] is True
    assert "\\begin{tikzpicture}" in r["tikz"]
    assert "image" not in r
