# 评测协议、结果与效度威胁（EVALUATION）

> 本文件把「评测证据」单独成文，目的是让评审能核对：测了什么、怎么测、结果如何、哪些结论还不能下。
> 所有数字都来自当前仓库内的数据集与脚本，可用文中命令复现；完整报告在 `backend/eval/*_report.json`。

## 1 研究问题与证据链

| 编号 | 研究问题 | 主要证据 | 状态 |
|---|---|---|---|
| RQ1 | 检索阶段加入重排（rerank）是否改善排序质量？ | `eval/run_eval.py`（离线关键词）与 `eval/rerank_eval.py`（qwen3-rerank cross-encoder） | ✅ 离线 + API 完成 |
| RQ2 | 程序化/语义校验能否识别引用/数值/语义错误，同时避免误杀正常答案？ | `eval/critic_eval.py`（46 条）+ `semantic_verify.py` 与回答级对照 | ✅ 离线 + 语义 pilot |
| RQ3 | 默认 ReAct 路径与固定 Planner 在工具选择/顺序、Critic 与最终回答上的表现如何？ | `tests/test_agent.py` + `eval/agent_eval.py`（离线与 live） | ✅ 已重跑默认 ReAct |
| RQ4 | 版本 diff 与 Future Work 抽取能否支撑「论文演进」分析？ | v1↔v7 案例 + 541 页长书/扫描件解析证据 | ✅ 案例级完成 |
| RQ5 | 普通 RAG / Guard Prompt / Guard+verify 的回答级差异？ | `eval/answer_eval.py`（12 题 × 3 条件，pilot） | ✅ pilot 完成 |

当前论文级证据的边界：**没有执行人工用户研究，只准备了方案与问卷（`docs/USER_STUDY_PROTOCOL.md`）**；回答级对照是 12 题、单次采样、自动语义裁判的 pilot，不等价于多评委人工标注的正式实验。这两项在 §5/§7 明确列为后续工作，不用离线数字替代。

## 2 数据集与构造

| 数据集 | 位置 | 规模 | 用途 | 标签来源 |
|---|---|---|---|---|
| 官方测试 PDF | `pdf/` | 4 份（v1、v7、v1_img、541 页长书） | 解析/OCR/版本 diff/长文档 | 赛题提供 |
| 检索 QA 集 | `eval/qa_set.json` | 12 个英文问题 | 检索 recall/MRR/nDCG | 人工给出 answer span → 金标页码 |
| 校验基准 | `eval/critic_cases.json` | 46 条答案 + 2 条盲区探针 | verify/Critic 的 pass/warn/fail | 人工按当前校验策略标注 |
| Agent 任务集 | `eval/agent_tasks.json` | 12 个任务（2 个多步） | 工具选择、顺序、参数完整性 | 人工给出期望工具序列 |
| 回答级对照 | `eval/answer_eval.py` 复用 `qa_set.json` | 12 题 × 3 条件（pilot） | 程序化 fail、语义支持率、拒答率、span 命中 | 自动程序校验 + LLM 语义裁判 |
| OCR 证据 | `baseline/ocr_check.json` | 4 份 PDF | 确认扫描件确实走 OCR、矢量件不走 OCR | 解析器运行日志 |

校验基准的构造说明：`critic_cases.json` 中每条样例包含 **答案 + 少量检索片段（hit set）**，标签写在 `expected_verify_status` / `expected_critic_status`。覆盖 6 类硬错误（引用越界、编造数值、标错片段、无引用数值等）和 4 类正常/豁免情况（年份、页码、列表编号、数值等价写法、证据不足）。这是**实现级一致性测试**，不等价于真实模型输出分布，不能当成完整的 RAG 评测。

## 3 实验设置与指标

### 3.1 运行模式

- 检索评测：离线 sparse 检索（`run_eval.py` 显式关闭 dense 与 cross-encoder，保证 CI 可复现）；真实 cross-encoder 使用 `rerank_eval.py` 单独报告（qwen3-rerank，需 API Key）。
- 校验评测：离线执行 `verify.verify_answer` 与 `critic.critique`；语义核验（LLM 裁判）单独报告并在 QA/Agent 链路中启用，测试默认关闭。
- Agent 评测：默认离线规则规划（CI）；`--live` 调用真实 API，当前默认走 ReAct Function Calling（研究类请求首轮 `tool_choice=required`），失败时回退固定 Planner。`agent_eval_report_live.json` 为 2026-12-26 的 ReAct 结果；历史固定 Planner 结果归档为 `agent_eval_report_live_planner.json`。
- 线上回答级对照：`answer_eval.py` 已完成 12 题 × 3 条件 pilot；脚本支持 `--repeat`。

### 3.2 指标定义

**检索**（页面级去重，同一页多个 chunk 只算一次）：

- `recall@k`：前 k 个结果是否命中至少一个金标页码；
- `MRR`：第一个金标页码的倒数排名；
- `nDCG@5`：二值相关性的 5 位归一化折损累计增益。

**校验 / Critic**：

- `status_accuracy`：预测的 pass/warn/fail 与人工标签一致的比例；
- 对 fail、warn 分别计算 precision / recall / F1；
- `fail` 表示硬拒答；`warn` 表示提示人工复核但不拒答。

**Agent**：

- 一次任务成功 = 期望工具全部出现且顺序正确（子序列匹配）+ 每个 step 的 `params.query` 非空；
- 线上成功还要求 Critic 非 fail 且答案非空；
- 多步任务 = 期望工具数 > 1；
- 「平均步数」：线上 ReAct 取实际工具调用/观察步数；固定 Planner 取初始计划步数；两者不可直接比较。
- 离线成功只说明「规则规划器 + 计划执行」的规划/顺序层面；线上成功说明工具选择/顺序和 Critic，不代表答案正确性。

**回答级对照**：

- `programmatic_fail_rate`：现有程序化 verify 判 fail 的答案比例（条件 A/B 的后验评分）；
- `claim_support_rate`：语义裁判判 supported 的带引用断言 / 全部带引用断言；
- `answers_with_unsupported`：至少含一条 unsupported 断言的答案数；
- `refusal_rate`：最终条件 C 中被拒答的答案比例；
- `gold_span_hit_rate`：答案包含人工 span 的比例（粗粒度诊断，不等于正确性）。

## 4 结果

### 4.1 RQ1：rerank 消融（12 个问题，v7，同一 sparse 召回集）

| 指标 | 不重排 | + 关键词重排 | + qwen3-rerank cross-encoder |
|---|---:|---:|---:|
| recall@5 | 1.0000 | 1.0000 | 1.0000 |
| recall@10 | 1.0000 | 1.0000 | 1.0000 |
| MRR | 0.7736 | **0.8819** | **0.9167** |
| nDCG@5 | 0.7873 | **0.8275** | **0.8485** |

- 离线基线：`run_eval.py` 强制 sparse + 关键词重排（不依赖 Key），结果与历史一致。
- 真实 cross-encoder：`rerank_eval.py` 在同一召回集上调用 DashScope `qwen3-rerank`，MRR 0.8819→0.9167、nDCG@5 0.8275→0.8485；平均每次约 0.475 s（本机，含网络/API）。
- 解读：top-5 召回已经饱和，重排主要改善「金标页排在更靠前的位置」；这是 12 题、单篇 v7 的小样本结论，不外推到 dense、其他模型或真实 20 篇图谱。
- 复现：`python eval/run_eval.py`（离线）、`python eval/rerank_eval.py`（cross-encoder，需要 Key）。

### 4.2 RQ2：程序化校验基准（46 条）

| 系统 | status 准确率 | fail P/R/F1 | warn P/R/F1 |
|---|---:|---:|---:|
| verify | 1.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |
| verify + Critic | 1.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |

46 条样例的标签分布：verify 为 pass 18 / warn 6 / fail 22，Critic 为 pass 16 / warn 8 / fail 22；覆盖 citation_out_of_range（8）、fabricated_number（9）、misplaced_number（6）、uncited_numeric（5）、insufficient_evidence（4）、year/page/list 豁免、数值等价写法，以及 2 条 Critic 特有的无引用断言/目标覆盖样例。Markdown 小节编号豁免由 `test_verify.py` 覆盖。

**已知盲区（不计入主指标，单独运行并如实列出）**：

| 探针 | 直观期望 | 实际 verify | 实际 Critic | 说明 |
|---|---|---|---|---|
| 混合回答中一句带引用、另一句数值无引用 | fail | pass | pass | verify 的「无引用数值」检查只在整段回答完全没有 `[n]` 时触发 |
| 数值引用正确、语义结论超出原文 | fail/warn | pass | pass | 程序只做引用编号与数值集合核对，不做语义蕴含判定 |

结论：这条链接（verify + Critic）本身能做到的是**可复核的引用/数值一致性约束**。2026-12-26 新增的 `semantic_verify.py` 对带 `[n]` 的句子做 LLM 语义裁判（支持/无依据/矛盾），contradicted 与严格模式下 unsupported 会拒答；但它不是独立 NLI，只核验带引用句子，仍需在 §5 的边界内表述。复现：`cd backend && python eval/critic_eval.py`（产出 `eval/critic_eval_report.json`）。

### 4.3 RQ3：Agent 任务评测（离线规则 + 默认 ReAct live）

| 指标 | 离线规则（CI） | live：默认 ReAct（2026-12-26） |
|---|---:|---:|
| 任务数 | 12 | 12 |
| 成功数 | 12 | **8** |
| 任务成功率 | 1.0000 | **0.6667** |
| 多步任务数 | 2 | 2 |
| 多步成功率 | 1.0000 | **0.5000** |
| 平均计划/工具步数 | 1.17 | **1.25** |
| `plan_source` | rule | `react`：12/12 |
| 工具召回 + 顺序 | 12/12 | **12/12** |

说明：本轮运行前已把旧的固定 Planner 12/12 报告归档为 `agent_eval_report_live_planner.json`，随后用默认 ReAct 路径重跑。ReAct 在 12 条任务的工具选择与顺序上全部正确；端到端 8/12 的失败集中在最终回答被 Critic/语义核验拒绝（例如：回答里出现工具结果没有的数字、语义裁判判定 unsupported/contradicted、或引用编号与被校验对象不一致），不是“不会选工具”。注意 live 评测可能触发 `ingest_papers` 改变本地论文库（本次库内为 v1/v7/BERT 三篇）；复跑前请备份 `papers/` 或换用库副本。平均步数 1.25 是实际工具调用/观察步数，不等同于固定 Planner 的初始计划步数。该结果也提示：在强校验下，Agent 的最终合成仍需改进（例如让 Writer 只用工具结果、避免工具结果内部编号冲突、对数值豁免做更细粒度检查）。复现：`python eval/agent_eval.py --live`（需要 `.env` API Key 与已入库论文；产出 `eval/agent_eval_report_live.json`）；离线 CI 入口仍为 `python eval/agent_eval.py`（产出 `eval/agent_eval_report.json`）。**历史固定 Planner 的 12/12 不能再作为默认路径成绩引用。**

### 4.4 测试与工程证据

- `pytest tests -q`：**124 passed**（分组见 `VERIFY.md`）；新增 cross-encoder rerank 2 例、语义核验 6 例、语义集成 1 例、自定义拒答 1 例、标识符/编号豁免 1 例等。
- 前端 `vue-tsc --noEmit`、`eslint .`、`vite build` 均通过；CI 已接入类型检查与 lint。测试优先读取仓库 `pdf/`，CI 无需本地 `backend/papers`。
- OCR / 解析证据：`baseline/ocr_check.json`（v1/v7 不走 OCR；v1_img 15/15 页走 OCR；541 页书仅 4 页走 OCR，说明触发器按页面而非整篇判定）。
- v1↔v7 版本 diff 实测：摘要 BLEU 41.0→41.8、参考文献 36→40（新增 6、删除 2）；这是解析与对齐链路的案例级证据。

### 4.5 RQ5：回答级三条件对照（pilot，12 题 × 3 条件 × 1 次）

脚本 `eval/answer_eval.py` 在同一组检索片段上生成：A 普通 RAG（只要求 `[n]` 标注）、B `GUARD_PROMPT`、C Guard+程序化/语义校验（与 `/qa` 相同，可能拒答）。三条件都再用同一程序化校验与 LLM 语义裁判做**不依赖条件的**后期评分；`gold_span_hit` 是 span 子串诊断。

| 指标 | A 普通 RAG | B Guard | C Guard+verify（最终输出） |
|---|---:|---:|---:|
| 程序化 fail 率 | 0.3333 | **0.2500** | —（已转化为拒答） |
| 语义 claim 支持率 | 0.7727（17/22） | **0.8929**（25/28） | — |
| 含 unsupported 的回答 | 3/12 | 2/12 | — |
| gold span 命中率（raw） | 0.9167 | 1.0000 | — |
| 拒答率 | — | — | **0.4167（5/12）** |
| 接受率 / 接受答案 span 命中 | — | — | **0.5833 / 0.5833** |

解读（严格限定为 pilot）：Guard 使程序化错误率下降、语义支持率上升；再加上 verify 后，5 条回答被拒答，保留的 7 条都命中 gold span。也就是说，强校验用近 42% 的拒答换取更保守的接受。样本只有 12 题、单次，gold span 不是答案正确性，语义裁判与生成模型同源；不能据此宣称“真实用户效率提升”。下一步是 20 题 × 3 条件 × 3 次重复 + 人工标注（见 §7）。报告：`backend/eval/answer_eval_report.json`。

## 5 误差分析与已知局限

1. **校验范围**：程序化层验证引用编号范围、数值在片段中的存在性与标错片段；语义层用 LLM 裁判核验带引用句子，但**不是独立 NLI**、可能有同源偏好，且不覆盖无引用断言；数值按归一化精确匹配，不支持单位换算；因此「无引用语义编造」等仍可能漏检（见 4.2 探针）。
2. **检索引擎**：离线结果是 sparse-only；dense 缺失时脚本明确降级；关键词重排对同义词/跨语言不敏感；cross-encoder 只做单篇 v7 的 12 题验证。
3. **任务规模**：12 条 QA、12 条 Agent 任务、46 条校验样例、回答级 12 题 × 3 条件，均为小样本；没有置信区间、重复采样（pilot 为 1 次）或显著性检验。
4. **领域/语言**：检索 QA 为单篇英文论文，缺少跨学科和中文论文的独立评测；不能声称「任意学科」都达到同样指标。
5. **Agent**：默认 ReAct live 12 任务已运行一次，工具选择/顺序 12/12、端到端 8/12；成功标准是工具选择/顺序 + Critic 非 fail + 答案非空，不衡量答案正确性；失败主要来自最终回答校验。
6. **解析**：扫描件 OCR 仍会有英文空格缺失；公式/复杂表格的 LaTeX/结构化还原有限；这些会影响下游检索/图谱，需要在论文处理流程中人工复核。
7. **基准性质**：46 条校验样例是按当前策略人工构造的实现一致性测试，存在「按策略写样例」的构造效度风险；真实模型输出的分布、误杀率与跨模型稳健性仍需独立标注集验证。
8. **前端与交互**：已接入 vue-tsc 与 ESLint（CI 通过），但无前端单元测试、E2E 未进 CI；中英联动滚动按滚动比例同步而非段落锚点；PDF 阅读器只渲染 canvas、未启用文本层，不能划选文本；无移动端适配证据。性能方面已补 `bench_perf.py` 与 `docs/PERFORMANCE.md`：541 页长书解析为真实文档实测，图谱为合成论文集合的后端图计算基准；**前端 ECharts 渲染帧率、多文档并发压测与重复采样仍缺**，合成数据不外推为真实论文图谱。

## 6 效度威胁（Threats to Validity）

- **构念效度**：用「引用/数值一致」与 LLM 语义裁判近似「回答可信」是不完整的；LLM 裁判本身有系统性误差，答案正确性/完整性仍未被人工金标覆盖。
- **内部效度**：检索指标来自单一 v7 文档、单一 QA 集；校验指标依赖人工标签与当前策略；离线 Agent 评测依赖规则规划器，线上 Agent 为单模型单次运行；ReAct 的提示词/工具映射经过本轮优化，存在对 12 题任务集的适配风险。
- **外部效度**：缺少跨领域、跨语言、多用户样本；OCR 扫描件、541 页书只作为系统稳定性案例，不作为统计结论。
- **结论效度**：N 小、无统计检验；rerank 的提升可能来自关键词重排对该 QA 集的偏置，需要更大数据集复核。

因此本文的可引用结论限定为：
> 在单篇论文的 12 条检索问题上，离线关键词重排提高排序质量（MRR 0.7736→0.8819），真实 qwen3-rerank cross-encoder 进一步提高到 0.9167；程序化校验在 46 条人工样例上按既定策略达到 100% 状态一致，语义核验补充了 LLM 裁判（有边界）；默认 ReAct Agent 的工具选择/顺序 12/12，端到端 8/12（固定 Planner 历史 12/12 另存），回答级 3 条件 pilot 见上文；以上均为小样本，用户研究尚未执行。

## 7 后续实验（优先级）

1. **回答级三组对照（扩大）**：当前已完成 12 题 × 3 条件 × 1 次的 pilot；下一步扩到 20 题 × 3 条件 × 3 次采样，并加入人工/双人核对引用与数值，报告均值/方差。
2. **线上 Agent 重复评测与答案判定**：在 12 任务上重复采样、报告均值/方差，并增加人工正确性判定；当前 success 覆盖工具/顺序/Critic/非空，不覆盖答案语义正确性。
3. **跨领域/中文样本**：补 2–3 篇非 CS 或中文论文，重复 RQ1/RQ2/RQ3。
4. **语义校验升级**：将 LLM judge 替换/补充为独立 NLI 模型，并做 NLI vs LLM judge 的消融；继续界定「无引用断言」的范围。
5. **用户研究**：按 `docs/USER_STUDY_PROTOCOL.md` 的 5–10 位研究生方案执行，比较通用 RAG 与本系统，收集 trust / traceability / usefulness 评分与开放反馈。

## 8 复现命令

```cmd
cd backend
.venv\Scripts\python.exe -m pytest tests -q          :: 124 passed
.venv\Scripts\python.exe eval\run_eval.py            :: 检索 + 离线关键词重排
.venv\Scripts\python.exe eval\rerank_eval.py         :: qwen3-rerank cross-encoder（需 Key）
.venv\Scripts\python.exe eval\critic_eval.py         :: 校验基准
.venv\Scripts\python.exe eval\agent_eval.py          :: Agent 离线规则
.venv\Scripts\python.exe eval\agent_eval.py --live   :: 默认 ReAct 全链路（需 Key）
.venv\Scripts\python.exe eval\answer_eval.py         :: 回答级 3 条件 pilot（需 Key）
```

## 9 相关文件

- 数据集：`backend/eval/qa_set.json`、`critic_cases.json`、`agent_tasks.json`
- 报告：`backend/eval/eval_report.json`、`rerank_eval_report.json`、`critic_eval_report.json`、`agent_eval_report.json`（离线）、`agent_eval_report_live.json`（默认 ReAct 8/12、工具召回/顺序 12/12）、`agent_eval_report_live_planner.json`（固定 Planner 历史 12/12）、`answer_eval_report.json`
- 解析/OCR 证据：`baseline/ocr_check.json`
- 相关工作定位：`docs/RELATED_WORK.md`
- 测试清单：`VERIFY.md`；答辩口径：`docs/DEFENSE.md`
