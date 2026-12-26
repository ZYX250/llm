# 科研助手 Agent 应用系统 · 技术文档

> 版本：v2（90 分档改造后）　|　对应源码：`backend/`、`frontend/`　|　评测数据均可用命令复现
> 本文档只写「源码中真实存在且可复现」的机制，不写计划实现的能力；数字出处见各节引用。

## 1 架构总览

```
┌───────────────────────────────────────────────────────────────┐
│  前端 Vue3 + Vite（阅读 / 问答 / 检索 / 图谱 / 写作 / Agent）      │
│  · 阅读：分页正文 + 中英对照 + 真实标题树目录（无标题树回退每页概览）    │
│  · 问答：SSE 流式 + 溯源锚点 + 置信度 + Critic 校验               │
│  · Agent：Planner→Executor→Writer→Critic 状态机 + token 流式        │
└──────────────┬───────────────────────────────────────────────┘
               │ /api（vite 代理 / nginx 反代，去掉前缀）
┌──────────────▼───────────────────────────────────────────────┐
│  FastAPI 后端（28+ 端点）                                      │
│  /upload→后台解析→paper.json  /qa + /qa/stream                  │
│  /papers/{id}/diff/{other}  /papers/{id}/future-work            │
│  /graph  /search/arxiv  /search/feedback  /agent/plan  /agent/chat │
└───┬──────────┬────────────┬──────────────┬──────────────────┘
    ▼          ▼            ▼              ▼
 解析引擎     检索层         Agent 编排      外部能力
 pdf_parser  vectorstore    planner/critic  arxiv_engine
 pdf_layout  + rerank       agent.py        viz_engine / graph_engine
```

分层职责：`pdf_parser`（多模态解析）/ `pdf_layout`（双栏阅读顺序 A3）/ `vectorstore`（TF-IDF+Dense+RRF）/ `rerank`（重排）/ `planner`+`critic`+`agent`（编排）/ `verify`（程序化抗幻觉）/ `diff_engine`（版本对齐）/ `future_work`（idea 抽取）/ `graph_engine`（图谱）/ `feedback`（反馈）/ `arxiv_engine`（检索）。

## 2 解析与结构化（P0-6）

统一产出 `paper.json`（schema：`backend/paper.schema.json`），下游 RAG / diff / 图谱 / Agent 复用同一份结构。

| 字段 | 实现 | v1/v7 实测 |
|---|---|---|
| 标题树 | PDF outline 优先，字号聚类兜底；H1–H3 + number + parent_id | 158–170 条伪标题 → **22 条真实层级**，0 噪声 |
| 作者 | 第 1 页作者区按行/字号/字体/邮箱抽取 | **8/8 全对**（name+affiliation+email+order） |
| 摘要 | 第 1 页正文 + 脚注/章节截断 | 去除 ∗†‡ 脚注与 arXiv 侧栏残留 |
| 表格 | find_tables + 列数 >15 判假阳性过滤 | 6 → 2 干净表 + Table 1–4 图注 |
| 图表 | 图注正则 + 光栅图块 | Figure 1–5 + 3 图块 |
| 公式 | 数学字体启发式 + `$...$` 路径 | 8 条（行级文本，LaTeX 结构化见 §8 局限） |
| 阅读顺序 | 单栏 sort=True；双栏 pdf_layout A3 | 单栏 v1/v7 与基线 diff 为空 |

复现：`cd backend && python -c "import pdf_parser; print(pdf_parser.parse_pdf('../pdf/1706.03762v7.pdf')['headings'])"`

## 3 多角色 Agent 状态机：Planner → Executor → Writer → Critic（P2-1）

- **PlannerAgent**（`planner.py`）：执行前把意图拆成有序多步工具计划（含参数与理由）；有 API Key 时走 LLM JSON 规划，失败/离线回退规则。接口 `GET /agent/plan?q=` 可预览。
- **ExecutorAgent**（`agent.py`）：按计划顺序执行工具，把结果写入共享黑板；发出 `step` 事件与 `state` 迁移事件。
- **WriterAgent**：基于编号工具观察撰写；`stream=True` 时用 `llm.stream_chat` 产出 `token` 事件，最终回答可 token 级流式；非流式用于 `/agent/chat` 与评测。
- **CriticAgent**（`critic.py` / `verify.py` / `semantic_verify.py`）：引用越界、数值无出处/标错、未标注断言、目标覆盖，以及带引用句子的语义支持/矛盾核验；fail 时触发 Writer 修订一次，仍 fail 则拒答；结构编号（年份/页码/行首序号/Markdown 小节编号）与标识符/日期豁免。
- 状态机：`planning → executing → drafting ⇄ critiquing/revising → done/refused`；共享黑板保存 plan/observations/draft/verdict/trace，SSE 事件为 `state/step/token/replace/final`。
- 线上实测（2026-12-26，默认 ReAct，首轮 `tool_choice=required`）：工具召回/顺序 12/12、端到端 8/12、多步 1/2、平均 1.25 步；固定 Planner 历史 12/12 归档为 `agent_eval_report_live_planner.json`，不能再作为默认路径成绩。

## 4 检索与评测（P2-2）

- 两阶段：混合检索（TF-IDF + Dense，RRF 定序）→ `rerank.py` 重排（在 `_expand_retrieval` 内执行，`/qa`、`/qa/stream`、Agent 的 `rag_qa` 共用；默认调用 qwen3-rerank cross-encoder，API 失败/无 Key 时降级关键词重排）。
- 评测：`backend/eval/run_eval.py`，12 条固定 QA（问题→answer span→gold 页），页面级去重。

| 指标 | 无重排 | + 关键词重排 | + qwen3-rerank |
|---|---:|---:|---:|
| recall@5 / recall@10 | 1.0 / 1.0 | 1.0 / 1.0 | 1.0 / 1.0 |
| MRR | 0.7736 | **0.8819** | **0.9167** |
| nDCG@5 | 0.7873 | **0.8275** | **0.8485** |

复现：`cd backend && python eval/run_eval.py`（离线关键词）与 `python eval/rerank_eval.py`（qwen3-rerank，需 Key；产出 rerank_eval_report.json）。两者都基于单篇 v7 的 12 题 sparse 召回。

- Agent 任务评测：`backend/eval/agent_eval.py` + `agent_tasks.json`（12 个任务，其中 2 个多步）；离线规则规划 12/12（1.17 步）；默认 ReAct live 8/12（工具召回/顺序 12/12、多步 1/2、平均 1.25 步）；固定 Planner 历史 12/12（1.75 步）另存 `agent_eval_report_live_planner.json`。
- 校验基准与回答级对照：`critic_cases.json` 46 条 + 2 探针，verify/Critic 状态一致率 1.0、fail/warn P/R/F1 1.0；`answer_eval_report.json` 为 12 题 × 3 条件 pilot（Guard 语义支持率 0.7727→0.8929，Guard+verify 拒答 5/12）；两类程序化盲区与语义裁判边界见 `docs/EVALUATION.md`。
- 相关工作和定位：`docs/RELATED_WORK.md`。

## 5 创新闭环（P1）

- **版本 diff**（`diff_engine.py`）：v1↔v7 摘要/正文/参考文献三层对齐。实测捕获 **BLEU 41.0→41.8**、43 处正文修订、**参考文献 36→40（新增 6、删除 2）**。接口 `GET /papers/{id}/diff/{other}`。
- **Future Work 抽取**（`future_work.py`）：从 Conclusion 抽取原子 idea，实测抽出 2 条（扩展到其他模态 / 受限注意力处理图像音频视频）。接口 `GET /papers/{id}/future-work`。
- **图谱**（`graph_engine.py`）：引用边 + 版本边，每条边带 evidence；PageRank 基石 / 出入度衍生；节点带 year/venue/authors/arxiv_id。
- **反馈与版本策略**：点赞/踩持久化（`feedback.py`）+ 版本 keep/overwrite/keep_both（`POST /papers/{id}/version`）。

## 6 复现指南

- 本地：`python start.py`（详见 README）。
- Docker：`copy backend\.env.example backend\.env` → `docker compose up --build`。
- 测试：`cd backend && .venv\Scripts\python.exe -m pytest tests -q` → **124 passed**。
- 代码规范：`backend/.ruff.toml`（ruff）；CI 见 `.github/workflows/ci.yml`。

## 7 评测与测试

- 124 条 pytest：原 83 条 + ReAct 3 + GitHub 校验 6 + arXiv 追踪 2 + 旧 idea 校验 4 + 引用含金量 2 + 自动入库/正文引用定位 4 + CSV→TikZ 6 + arXiv 查询构造 3 + cross-encoder rerank 2 + 语义核验 6 + 语义集成 1 + 自定义拒答 1 + 标识符/编号豁免 1。
- 检索评测：§4；程序化校验基准与回答级对照协议见 `docs/EVALUATION.md`。
- CI 的测试与离线评测不依赖 LLM/API key；线上 Agent 评测（`--live`）需要 `.env` 中的 API Key。

## 8 已知局限与后续

- 公式为「行级文本识别 + 页码定位」，未做 LaTeX 结构化还原（需 MinerU/pix2tex）。
- 表格结构用 PyMuPDF find_tables，复杂三线表列数偏少（已过滤假阳性，结构化还原待加强）。
- 阅读页已支持 PDF.js 原版渲染（翻页/缩放/自适应）、引用 `[n]` 跳转、中英联动滚动、划词翻译；KaTeX 已本地化（`public/katex/`）。PDF 画布层暂不支持文本选择（公式渲染以文字模式为准）。
- rerank：离线关键词（MRR 0.7736→0.8819）与 qwen3-rerank cross-encoder（0.8819→0.9167）已分别对照；dense 消融与更大题库未做。
- 程序化校验只检查引用编号、数值与目标覆盖；语义核验是 LLM 裁判而非独立 NLI，只核验带引用句子；46 条基准中混合回答未引用数值、语义越界两类盲区仍存在（`EVALUATION.md` §4–5）。
- Agent 是单底层模型的多角色状态机/ReAct，不是多模型协同；默认 ReAct live 仅单次 12 题（8/12），尚无重复采样与人工答案正确性判定。
- 「谁解决/仍开放」用关键词 AND/OR 检索 + 时间线/相似度判定，仍需人工复核；反馈已落盘但尚未接入排序；一键入库已实现（`/ingest/arxiv`，仅 arXiv、无批量队列/重试）。
- 单机内存向量库、单用户会话；多租户与任务队列为后续工作。

## 附录：接口清单（新增/变更）

`GET /papers/{id}/diff/{other}`、`GET /papers/{id}/future-work`、`GET /agent/plan?q=`、`POST/GET /search/feedback`、`POST /papers/{id}/version`；`/qa`、`/qa/stream` 响应新增 `critic` 字段；`/graph` 节点带元数据、边带 evidence。
