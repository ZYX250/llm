"""pdf_layout.py — 基于 span 覆盖率的 PDF 阅读顺序分析（修正版 A3）

为什么不能按 block.x0 取中位数分栏：
- 在 1706.03762v1/v7 这类单栏 PDF 上，PyMuPDF 的 block/line bbox 是整行
  (x0=108, x1=504)，median(x0) 会落在文字中间，left/right 两组都非空，
  于是被误判成“双栏”；随后“先左组、再右组”会把正文段落次序打乱。
- 即使真的是双栏，block/line bbox 也可能把左右栏同一基线的两行合并成一个
  line（span 仍然分开）。因此必须用 span 级 bbox 找 gutter，再用 span 组
  拆行，不能只看 block/line.x0。

算法：
1) 取 get_text("dict") 的 line/span；
2) 用 span 在页面中部的“垂直覆盖率”找 gutter（整行正文覆盖处不算）；
3) 没有 gutter → 单栏，按 block y 排序（保持段落块，不拆行）；
4) 有 gutter → 用 span 把跨栏的 line 拆成左/右 line unit；
5) 全宽标题/摘要/图表作为 span unit，按 y 切 band；
6) band 内先左栏后右栏，再按 y 聚成段落。

用法：
    from pdf_layout import analyze_page, page_text
    layout = analyze_page(page)
    text = layout["all_text"]
"""

from __future__ import annotations

from dataclasses import dataclass

# ----------------------------- 数据模型 -----------------------------

@dataclass
class Span:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def center(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class Line:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    spans: list[Span]
    role: str = "body"          # body / header / footer

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def center(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class Unit:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    column: str = "single"      # left / right / span
    role: str = "body"          # body / title / abstract
    order: int = 0

    @property
    def width(self) -> float:
        return self.x1 - self.x0


# ----------------------------- 提取 -----------------------------

def _lines(page) -> list[Line]:
    out: list[Line] = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for ln in b.get("lines", []):
            spans: list[Span] = []
            for s in ln.get("spans", []):
                txt = (s.get("text") or "").strip()
                if not txt:
                    continue
                x0, y0, x1, y1 = s["bbox"]
                if x1 <= x0 or y1 <= y0:
                    continue
                spans.append(Span(x0, y0, x1, y1, txt))
            if not spans:
                continue
            bx0 = min(s.x0 for s in spans)
            by0 = min(s.y0 for s in spans)
            bx1 = max(s.x1 for s in spans)
            by1 = max(s.y1 for s in spans)
            text = "".join(s.text for s in spans).strip()
            if text:
                out.append(Line(bx0, by0, bx1, by1, text, spans))
    return out


def _mark_headers(lines: list[Line], h: float) -> None:
    for ln in lines:
        if ln.y1 <= h * 0.05:
            ln.role = "header"
        elif ln.y0 >= h * 0.94:
            ln.role = "footer"


# ----------------------------- gutter 检测 -----------------------------

def _is_center_wide(s: Span, w: float) -> bool:
    """标题/摘要/全宽图表：很宽且居中；找 gutter 时排除，避免盖住空白带。"""
    return s.width >= w * 0.55 and w * 0.25 <= s.center <= w * 0.75


def _union_height(intervals) -> float:
    items = sorted(intervals)
    if not items:
        return 0.0
    total = 0.0
    cur_s, cur_e = items[0]
    for s, e in items[1:]:
        if s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            total += cur_e - cur_s
            cur_s, cur_e = s, e
    return total + cur_e - cur_s


def _coverage(x: float, spans: list[Span], h: float) -> float:
    return _union_height(
        (s.y0, s.y1) for s in spans if s.x0 < x < s.x1
    ) / max(h, 1.0)


def _paired_rows(left: list[Span], right: list[Span]) -> int:
    """统计左右栏在同一基线上成对出现的行数。

    单栏 references/图注页也可能出现“左右都有 span”的假象，但它们通常不是
    逐行成对的；真正的双栏正文几乎每一行左右各有一条，paired 会接近行数。
    """
    used: set[int] = set()
    pairs = 0
    for l in left:
        lh = max(l.y1 - l.y0, 1.0)
        for j, r in enumerate(right):
            if j in used:
                continue
            # 真正的两栏之间有一条 gutter；同一行里相邻的斜体/引用 span 之间
            # 通常几乎没有水平空隙，不能当成“左右两栏”。
            if r.x0 - l.x1 < 2.0:
                continue
            ov = min(l.y1, r.y1) - max(l.y0, r.y0)
            if ov > 0.5 * min(lh, max(r.y1 - r.y0, 1.0)):
                pairs += 1
                used.add(j)
                break
    return pairs



def _find_gutter(lines: list[Line], w: float, h: float) -> dict | None:
    """用 span 覆盖找 gutter；单栏整行 span 会覆盖所有 x，因此不会命中。"""
    # 先做一个很便宜的“页面类型”预判：真正的双栏正文，下半页应有大量
    # “窄 span 的长文本行”。单栏正文的 span 接近整页宽；references/图注页
    # 的 span 往往很宽或文本很短，都不应该被拆成左右栏。
    lower = [ln for ln in lines if ln.role == "body" and ln.y0 >= h * 0.30]
    if len(lower) < 10:
        return None
    narrow = [
        ln for ln in lower
        if max((s.width for s in ln.spans), default=0.0) <= w * 0.55
        and len(ln.text) >= 15
    ]
    if len(narrow) < 0.5 * len(lower):
        return None

    probe: list[Span] = []
    for ln in lines:
        if ln.role != "body":
            continue
        for s in ln.spans:
            if s.width < 2:
                continue
            if _is_center_wide(s, w):
                continue
            # 只看页面下半部分：第 1 页的标题/作者/摘要不参与栏判定
            if s.y0 < h * 0.30:
                continue
            probe.append(s)
    if len(probe) < 8:
        return None

    xmin, xmax = int(w * 0.22), int(w * 0.78)
    zero: list[int] = []
    for x in range(xmin, xmax + 1):
        if _coverage(x, probe, h) <= 0.03:
            zero.append(x)
    if not zero:
        return None

    runs: list[tuple[int, int]] = []
    start = prev = zero[0]
    for x in zero[1:]:
        if x == prev + 1:
            prev = x
        else:
            runs.append((start, prev))
            start = prev = x
    runs.append((start, prev))

    scored = []
    for s, e in runs:
        width = e - s + 1
        if width < 2:
            continue
        center = (s + e) / 2
        if not (w * 0.3 <= center <= w * 0.7):
            continue
        left = [x for x in probe if x.center < center]
        right = [x for x in probe if x.center >= center]
        if len(left) < 8 or len(right) < 8:
            continue
        cover_l = (max(x.y1 for x in left) - min(x.y0 for x in left)) / h
        cover_r = (max(x.y1 for x in right) - min(x.y0 for x in right)) / h
        if cover_l < 0.25 or cover_r < 0.25:
            continue
        # 必须是“逐行成对”的两栏，而不是单栏页面右侧的空白/图注
        pairs = _paired_rows(left, right)
        if pairs < 5 or pairs < 0.25 * min(len(left), len(right)):
            continue
        balance = min(len(left), len(right)) / max(len(left), len(right))
        scored.append((width * (0.5 + balance), center, width, len(left), len(right)))

    if not scored:
        return None
    scored.sort(reverse=True)
    _, center, width, nl, nr = scored[0]
    return {"gutter": center, "width": width, "left": nl, "right": nr}


# ----------------------------- 单位构建 -----------------------------

def _split_line(ln: Line, gutter: float, w: float) -> list[Unit]:
    """把一行拆成 span / left / right 单位；只有左右两组都远离 gutter 时才拆。"""
    left_spans = [s for s in ln.spans if s.center < gutter]
    right_spans = [s for s in ln.spans if s.center >= gutter]
    left_text = "".join(s.text for s in left_spans).strip()
    right_text = "".join(s.text for s in right_spans).strip()

    # 同一基线上左右两组都必须“明显在 gutter 两侧”，且中间有真实空隙，
    # 才认为是两栏被 PyMuPDF 合并成一行；否则只是同一行里的普通 span。
    far_enough = (
        left_spans and right_spans
        and all(s.center < gutter - 15 for s in left_spans)
        and all(s.center > gutter + 15 for s in right_spans)
        and min(s.x0 for s in right_spans) - max(s.x1 for s in left_spans) >= 2.0
    )
    if not far_enough:
        # 整行当一条：如果很宽，视为全宽标题/摘要/图注
        if ln.width >= w * 0.55:
            return [Unit(ln.x0, ln.y0, ln.x1, ln.y1, ln.text, "span", "body")]
        col = "left" if ln.center < gutter else "right"
        return [Unit(ln.x0, ln.y0, ln.x1, ln.y1, ln.text, col)]

    units: list[Unit] = []
    if left_text:
        xs = [s for s in left_spans if s.text]
        units.append(Unit(
            min(s.x0 for s in xs), min(s.y0 for s in xs),
            max(s.x1 for s in xs), max(s.y1 for s in xs),
            left_text, "left",
        ))
    if right_text:
        xs = [s for s in right_spans if s.text]
        units.append(Unit(
            min(s.x0 for s in xs), min(s.y0 for s in xs),
            max(s.x1 for s in xs), max(s.y1 for s in xs),
            right_text, "right",
        ))
    return units


def _single_text(page, lines: list[Line], h: float) -> str:
    """单栏：按 block 的 y 排序（block 已是段落块，比逐行拼接更可读）。"""
    blocks = []
    for b in page.get_text("blocks", sort=False):
        if len(b) < 7 or b[6] != 0:
            continue
        x0, y0, _x1, y1, text = b[0], b[1], b[2], b[3], b[4]
        text = (text or "").strip()
        if not text:
            continue
        if y1 <= h * 0.05 or y0 >= h * 0.94:
            continue
        blocks.append((y0, x0, text))
    blocks.sort(key=lambda t: (t[0], t[1]))
    return "\n\n".join(t[2] for t in blocks)


def _paragraphize(units: list[Unit]) -> str:
    """同栏相邻行按 y 间距聚成段落；段间空行。"""
    if not units:
        return ""
    gaps = [units[i + 1].y0 - units[i].y1 for i in range(len(units) - 1)]
    pos = [g for g in gaps if g > 0]
    median_h = sorted(pos)[len(pos) // 2] if pos else 4.0
    max_gap = max(6.0, median_h * 1.8)

    paras: list[str] = []
    buf: list[str] = []
    last: Unit | None = None
    for u in units:
        if last is not None and (u.column != last.column or (u.y0 - last.y1) > max_gap):
            if buf:
                paras.append(" ".join(buf))
                buf = []
        buf.append(u.text)
        last = u
    if buf:
        paras.append(" ".join(buf))
    return "\n\n".join(paras)


# ----------------------------- 主入口 -----------------------------

def _image_area(page) -> float:
    area = 0.0
    try:
        for info in page.get_image_info():
            x0, y0, x1, y1 = info.get("bbox", (0, 0, 0, 0))
            area += max(0.0, x1 - x0) * max(0.0, y1 - y0)
    except Exception:
        pass
    return area


def analyze_page(page) -> dict:
    w, h = page.rect.width, page.rect.height
    lines = _lines(page)
    _mark_headers(lines, h)
    body_lines = [ln for ln in lines if ln.role == "body"]

    if not body_lines:
        return {"layout_type": "empty", "confidence": 0.0, "gutter": None,
                "blocks": [], "all_text": ""}

    # 图页/海报页：图片占了大半页、文字又很少，不要按“两栏”拆图注
    text_len = sum(len(ln.text) for ln in body_lines)
    if text_len < 900 and _image_area(page) > 0.35 * w * h:
        return {
            "layout_type": "single",
            "confidence": 0.7,
            "gutter": None,
            "blocks": [],
            "all_text": _single_text(page, lines, h),
        }

    found = _find_gutter(lines, w, h)
    gutter = found["gutter"] if found else None

    # 单栏回退：没有可信 gutter 时绝不硬分两栏
    if gutter is None:
        return {
            "layout_type": "single",
            "confidence": 0.75,
            "gutter": None,
            "blocks": [],
            "all_text": _single_text(page, lines, h),
        }

    units: list[Unit] = []
    for ln in body_lines:
        units.extend(_split_line(ln, gutter, w))

    spans = sorted([u for u in units if u.column == "span"], key=lambda u: (u.y0, u.x0))

    def band_of(u: Unit) -> int:
        return sum(1 for s in spans if s.y1 <= u.y0 + 1.0)

    for u in units:
        if u.column == "left":
            u._key = (band_of(u), 0, u.y0, u.x0)  # type: ignore[attr-defined]
        elif u.column == "right":
            u._key = (band_of(u), 1, u.y0, u.x0)  # type: ignore[attr-defined]
        else:
            u._key = (band_of(u), -1, u.y0, u.x0)  # type: ignore[attr-defined]
    units.sort(key=lambda u: u._key)  # type: ignore[attr-defined]
    for i, u in enumerate(units):
        u.order = i
        if u.column == "span":
            u.role = "title" if u.y0 <= h * 0.22 else (
                "abstract" if u.y0 <= h * 0.48 else "body")

    # 按 band/column 分段聚合：span 单独成段，左右栏各自成段
    paras: list[str] = []
    group: list[Unit] = []
    for u in units:
        if not group:
            group = [u]
            continue
        prev = group[-1]
        same = (u.column == prev.column) and (band_of(u) == band_of(prev)) \
            and (u.column != "span")
        if same:
            group.append(u)
        else:
            if group[0].column == "span":
                paras.append(" ".join(x.text for x in group))
            else:
                paras.append(_paragraphize(group))
            group = [u]
    if group:
        if group[0].column == "span":
            paras.append(" ".join(x.text for x in group))
        else:
            paras.append(_paragraphize(group))

    return {
        "layout_type": "double",
        "confidence": 0.9,
        "gutter": round(gutter, 2),
        "blocks": [],
        "all_text": "\n\n".join(p for p in paras if p.strip()),
    }


def page_text(page) -> str:
    return analyze_page(page)["all_text"]

