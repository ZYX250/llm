# 性能基准（可复跑）

> 复跑：`cd backend && python eval/bench_perf.py` → 生成 `backend/eval/bench_perf_report.json`
> 仅重跑图谱部分：`python eval/bench_perf.py --graph-only`
> 本次实测时间：2026-12-26 16:03；环境：Python 3.11.9 / Windows 10；计时用 `time.perf_counter`，内存为 Windows PSAPI WorkingSet。**单次运行、无重复采样与置信区间，仅作量级参考。**

## 一、541 页长书解析（真实文档实测）

输入：赛题官方 `pdf/UnderstandingDeepLearning_02_09_26_C.pdf`（22 MB，541 页）

| 指标 | 实测值 |
|---|---|
| 解析总耗时 | **55.45 s**（约 10.25 s / 100 页） |
| 进程内存 | 起始 49.5 MB → 结束 88.6 MB，**峰值 WorkingSet 253.5 MB** |
| 抽取文本 | 1,565,055 字符 |
| 标题 / 表格 / 公式 | 181 / 11 / 30 |
| 参考文献 / 图注 / 图片 | 112 / 305 / 733 |
| 分块 chunks | 2,174 |
| OCR 页数 / warnings | 0 / 无 |

**与历史证据的差异（如实标注）**：`baseline/ocr_check.json` 记录该长书「4 页走 OCR」，本次实测为 **0 页走 OCR**。OCR 触发按「页面含图片且文本量不足」逐页判定（`pdf_parser.py::extract_text`），两次结果不同来自环境/依赖差异；此处以本次实测为准，不外推为"长书永不触发 OCR"。

## 二、图谱构建（合成论文集合，后端计算）

`build_graph` 含 PageRank 与中介中心性计算；先做一次 5 节点预热以消除首次初始化开销。

| 节点数 | 边数 | build_graph 耗时 |
|---:|---:|---:|
| 20 | 44 | **7.51 ms** |
| 50 | 176 | **40.61 ms** |
| 100 | 564 | **152.89 ms** |

**边界**：这是**合成论文集合**的压力测试，不是真实 20 篇论文的引用图谱；且只测后端图计算，**不测前端 ECharts 渲染帧率**。20+ 节点图谱的视觉流畅度仍需浏览器实测或演示视频佐证，不能由表中数据推出。

## 三、检索重排延迟（12 题，单篇 v7）

`eval/rerank_eval.py` 在同一召回集上比较离线关键词重排与 `qwen3-rerank`：

| 方式 | 平均单次延迟（含网络/API） | MRR / nDCG@5 |
|---|---:|---:|
| 离线关键词重排 | ~0 s（本地） | 0.8819 / 0.8275 |
| qwen3-rerank cross-encoder | **0.475 s** | **0.9167 / 0.8485** |

**边界**：延迟为本机到 DashScope 的一次请求平均值，受网络波动影响；不包含前端展示与并发排队；无重复采样与置信区间。详见 `backend/eval/rerank_eval_report.json`。

## 四、仍缺的量化数据

- 前端 ECharts 在 20/50/100 节点下的渲染帧率与交互延迟；
- 多文档并发上传/解析的吞吐与资源曲线；
- token 预算 / 显存显式管理策略（当前仅 `history[-8:]` 截断）；
- 重复采样与置信区间（本次为单次运行）。

以上在 `docs/EVALUATION.md` §5.8 与 `docs/VALIDATION.md` 中同步标注，未用合成数据替代。
