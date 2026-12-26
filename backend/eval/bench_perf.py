"""bench_perf.py — 可复跑的性能基准（长文解析 + 图谱构建）

运行：cd backend && python eval/bench_perf.py
产出：backend/eval/bench_perf_report.json

诚实边界：
- 解析基准使用赛题官方 541 页长书（仓库 pdf/ 下），是真实文档实测；
- 图谱基准使用**合成论文集合**做后端图计算压力测试，节点数可控但非真实 20 篇论文，
  且只测 build_graph 的 CPU 耗时，不测前端 ECharts 渲染帧率；
- 内存为 Windows 进程 WorkingSet / PeakWorkingSet（ctypes 调 PSAPI），其他平台记为 null。
"""
import ctypes
import json
import os
import platform
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "bench_perf_report.json")
BOOK = os.path.abspath(os.path.join(HERE, "..", "..", "pdf", "UnderstandingDeepLearning_02_09_26_C.pdf"))


class _PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("PageFaultCount", ctypes.c_uint32),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def _mem():
    """返回 (当前 RSS MB, 峰值 WorkingSet MB)；非 Windows 返回 (None, None)。"""
    if platform.system() != "Windows":
        return None, None
    try:
        fn = ctypes.windll.psapi.GetProcessMemoryInfo
        fn.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PMC), ctypes.c_uint32]
        fn.restype = ctypes.c_int
        c = _PMC()
        c.cb = ctypes.sizeof(_PMC)
        h = ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess())
        if fn(h, ctypes.byref(c), c.cb):
            return round(c.WorkingSetSize / 1048576, 1), round(c.PeakWorkingSetSize / 1048576, 1)
    except Exception:
        pass
    return None, None


def bench_parse():
    if not os.path.exists(BOOK):
        return {"status": "skipped", "reason": "官方 541 页长书不在 pdf/ 下（见 docs/EVIDENCE_INDEX.md 获取路径）"}
    from pdf_parser import parse_pdf
    rss0, _ = _mem()
    t0 = time.perf_counter()
    r = parse_pdf(BOOK)
    dt = time.perf_counter() - t0
    rss1, peak = _mem()
    return {
        "status": "ok",
        "file": os.path.basename(BOOK),
        "wall_seconds": round(dt, 2),
        "seconds_per_100_pages": round(dt / max(1, r["page_count"]) * 100, 2),
        "rss_before_MB": rss0, "rss_after_MB": rss1, "peak_working_set_MB": peak,
        "page_count": r["page_count"], "char_count": r["char_count"],
        "headings": len(r["headings"]), "tables": len(r["tables"]),
        "formulas": len(r["formulas"]), "references": len(r["references"]),
        "chunks": len(r["chunks"]), "figures": len(r["figures"]),
        "images": len(r["images"]), "ocr_pages": r["ocr_pages"],
        "used_ocr": r["used_ocr"], "warnings": r["parse_stats"]["warnings"],
    }


def _synthetic_papers(n):
    """合成 n 篇论文：标题互不重复且至少 3 个词，参考文献随机指向前序论文。"""
    topics = ["neural", "graph", "attention", "sparse", "vision", "language",
              "diffusion", "retrieval", "alignment", "planning", "reasoning", "survey"]
    papers = []
    for i in range(n):
        title = " ".join([topics[i % len(topics)], topics[(i * 7 + 3) % len(topics)],
                          "model", "study", str(i)])
        refs = []
        if i > 0:
            for j in (i - 1, max(0, i - 5)):
                t = papers[j]["title"]
                refs.append({"text": "See %s, Proc. 202%d." % (t, 2018 + j % 7)})
        papers.append({"id": "p%d" % i, "title": title, "references": refs,
                       "full_text": "We follow [1] and extend %s with [2] evaluations." % title,
                       "filename": "", "year": str(2018 + i % 7)})
    return papers


def bench_graph(sizes=(20, 50, 100)):
    from graph_engine import build_graph
    build_graph(_synthetic_papers(5))  # 预热：消除 networkx / 模块首次初始化的冷启动开销
    out = []
    for n in sizes:
        papers = _synthetic_papers(n)
        t0 = time.perf_counter()
        g = build_graph(papers)
        dt = time.perf_counter() - t0
        out.append({"nodes": n, "edges": len(g.get("links", [])),
                    "build_graph_ms": round(dt * 1000, 2),
                    "cornerstone": g.get("cornerstone"),
                    "note": "合成论文集合，仅测后端图计算，不代表前端渲染帧率"})
    return out


def main():
    if "--graph-only" in sys.argv and os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            report = json.load(f)
        report["graph_build_synthetic"] = bench_graph()
        report["method"] += "；图谱部分为增量重跑（含预热），未重复采样"
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        for g in report["graph_build_synthetic"]:
            print("nodes", g["nodes"], "edges", g["edges"], "ms", g["build_graph_ms"])
        return
    report = {
        "measured_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "environment": {"python": sys.version.split()[0], "platform": platform.platform()},
        "method": "time.perf_counter 墙钟计时；Windows PSAPI WorkingSet/PeakWorkingSet；单次运行，无重复采样与置信区间",
        "long_document_parse": bench_parse(),
        "graph_build_synthetic": bench_graph(),
        "limitations": [
            "单次运行、无重复采样/置信区间，仅作量级参考",
            "图谱为合成论文集合，且只测后端 build_graph（PageRank + 中介中心性），未测前端 ECharts 渲染帧率",
            "未做多文档并发压测与 token 预算/显存管理量化",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("saved:", OUT)


if __name__ == "__main__":
    main()
