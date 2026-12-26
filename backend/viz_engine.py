"""
viz_engine.py — 数据可视化与学术图注 Copilot
读取 CSV，生成折线图/柱状图/散点图/三维雷达图（base64 PNG），
并用大模型提炼学术规范的 Figure Caption。
"""
import base64
import io
import math
import re

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import llm

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def read_csv(text):
    """把前端上传的 CSV 文本直接读进 DataFrame。

    走 io.StringIO 而不是先落盘：图表请求是一次性的，落盘要多一次磁盘 IO
    和一套清理责任，而项目本来就不保留用户上传的中间文件——
    内存里读掉，请求结束即释放。
    """
    return pd.read_csv(io.StringIO(text))


def _to_b64(fig):
    """图存成 base64 PNG。dpi=110 + bbox_inches=tight 是清晰度与体积的折中：
    再高一档体积近乎翻倍，而图表在页面上只占一栏宽，肉眼看不出差别。
    存完立刻 plt.close：长时间运行的服务端不关图句柄会持续涨内存。
    """
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return "data:image/png;base64," + base64.b64encode(buf.read()).decode()


def make_chart(text, kind="line", x_col=None, y_col=None):
    """按 kind 画折线/柱状/散点；列名缺省时自动挑选，不让用户先填表单。

    挑选规则是「第一个数值列做 y、第一个类别列做 x」：用户丢进来的 CSV 往往
    没有表头约定，如果强制要求指定列名，点一次按钮就会变成填一次表单。
    结果统一回 base64 PNG，前端不必为图表再开一条图片路由，服务端也不留文件。
    """
    df = read_csv(text)
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    cat_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    if y_col and y_col in df.columns:
        yc = y_col
    elif num_cols:
        yc = num_cols[0]
    else:
        raise ValueError("找不到数值列")
    xc = x_col if (x_col and x_col in df.columns) else (cat_cols[0] if cat_cols else df.columns[0])

    fig, ax = plt.subplots(figsize=(7, 4.5))
    if kind == "line":
        ax.plot(df[xc].astype(str), df[yc], marker="o", color="#2266dd")
        ax.set_title(f"{yc} vs {xc} (line)")
    elif kind == "bar":
        ax.bar(df[xc].astype(str), df[yc], color="#5b8ff9")
        ax.set_title(f"{yc} vs {xc} (bar)")
    elif kind == "scatter":
        ax.scatter(df[xc], df[yc], color="#e8923a")
        ax.set_title(f"{yc} vs {xc} (scatter)")
    else:
        # 默认折线
        ax.plot(df[xc].astype(str), df[yc], marker="o", color="#2266dd")
        ax.set_title(f"{yc} vs {xc}")

    plt.xticks(rotation=30, ha="right")
    ax.set_xlabel(str(xc))
    ax.set_ylabel(str(yc))
    ax.grid(alpha=0.3)
    plt.tight_layout()
    return _to_b64(fig)


def make_radar3d(text, y_col=None):
    """三维雷达/柱状图。"""
    df = read_csv(text)
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    cat_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    yc = y_col if (y_col and y_col in df.columns) else (num_cols[0] if num_cols else df.columns[-1])
    xc = cat_cols[0] if cat_cols else df.columns[0]

    fig = plt.figure(figsize=(7, 5.5))
    ax = fig.add_subplot(111, projection="3d")
    xs = range(len(df))
    zs = df[yc].values
    ax.bar(list(xs), zs, zdir="y")
    ax.set_xticks(list(xs))
    ax.set_xticklabels(df[xc].astype(str).tolist(), rotation=45, ha="right", fontsize=8)
    ax.set_ylabel(str(xc))
    ax.set_zlabel(str(yc))
    ax.set_title(f"3D {yc} by {xc}")
    plt.tight_layout()
    return _to_b64(fig)


_TEX_MAP = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "%": r"\%",
    "&": r"\&", "#": r"\#", "_": r"\_", "$": r"\$",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


def _tex_escape(s):
    """转义 LaTeX 特殊字符：CSV 的列名/类别名常含 _、%、&，直接拼进 pgfplots 会编译失败。

    必须单趟扫描：逐字符 replace 会把前一步刚引入的反斜杠再次转义
    （% → \\% → \\textbackslash{}%），生成无法编译的脚本。
    """
    return re.sub(r"[\\{}%&#_$~^]", lambda m: _TEX_MAP[m.group(0)], str(s))


def make_tikz(text, x_col=None, y_col=None, kind="line", max_rows=60):
    """CSV → pgfplots/TikZ 矢量图脚本（离线确定性生成，不调用大模型）。

    与 make_chart 共用同一套列挑选规则，保证「位图预览」和「导出脚本」
    用的是同一份数据；max_rows 防止上万行 CSV 拼出无法编译的巨型坐标串。
    """
    df = read_csv(text).head(max_rows)
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    cat_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    if y_col and y_col in df.columns:
        yc = y_col
    elif num_cols:
        yc = num_cols[0]
    else:
        raise ValueError("找不到数值列")
    xc = x_col if (x_col and x_col in df.columns) else (cat_cols[0] if cat_cols else df.columns[0])

    # 含逗号的类别用 pgfplots 分组 {} 包住，否则会被 symbolic x coords 当成两个坐标
    xs = ["{%s}" % _tex_escape(v) if "," in v else _tex_escape(v)
          for v in df[xc].astype(str).tolist()]
    coords = []
    for xv, yv in zip(xs, df[yc].tolist(), strict=False):
        try:
            num = float(yv)
        except (TypeError, ValueError):
            continue
        if math.isnan(num) or math.isinf(num):
            continue
        coords.append("(%s,%.6g)" % (xv, num))
    if not coords:
        raise ValueError("没有可用于绘图的有效数值")

    axis_opts = [
        "width=0.85\\textwidth", "height=6cm",
        "xlabel={%s}" % _tex_escape(xc), "ylabel={%s}" % _tex_escape(yc),
        "symbolic x coords={%s}" % ",".join(xs),
        "xtick=data", "grid=major",
        "x tick label style={rotate=30,anchor=east}",
    ]
    if kind == "bar":
        axis_opts.append("ybar")
    addplot = "\\addplot[ybar,fill=blue!40] coordinates {" if kind == "bar" \
        else "\\addplot[mark=*,blue,thick] coordinates {"

    return (
        "% 由科研助手 Agent 从 CSV 自动生成；需 \\usepackage{pgfplots}\n"
        "\\begin{figure}[htbp]\n"
        "\\centering\n"
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[\n  " + ",\n  ".join(axis_opts) + "\n]\n" +
        addplot + " ".join(coords) + "};\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}\n"
        "\\caption{%s vs %s, generated from CSV data.}\n" %
        (_tex_escape(yc), _tex_escape(xc)) +
        "\\label{fig:csv-plot}\n"
        "\\end{figure}\n"
    )


def make_table(text):
    """把 CSV 前 30 行转成 HTML 表格，供前端直接渲染预览。

    截断到 30 行是必要的：实验数据动辄上千上万行，整表转 HTML 会让浏览器
    卡住好几秒；而预览的作用只是让用户核对「选对列了没有」，不需要全量。
    """
    df = read_csv(text)
    return df.head(30).to_html(classes="viz-table", border=0, index=False)


def make_caption(text, chart_desc):
    """用大模型提炼学术 Figure Caption。"""
    prompt = (
        "你是一名学术论文作者。基于下面 CSV 数据的统计信息和图表描述，"
        "写一段符合学术规范的 Figure Caption（含图表编号，说明趋势/对比/核心结论，60-120字，中英文各一句）：\n\n"
        f"CSV前几行：\n{text[:800]}\n\n图表描述：{chart_desc}"
    )
    try:
        return llm.chat([{"role": "user", "content": prompt}], temperature=0.4)
    except Exception as e:
        return f"（Caption 生成失败：{e}）"
