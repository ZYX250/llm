# 评测协议、结果与效度威胁（EVALUATION）

> 本文件把「评测证据」单独成文，目的是让评审能核对：测了什么、怎么测、结果如何、哪些结论还不能下。
> 所有数字都来自当前仓库内的数据集与脚本，可用文中命令复现；完整报告在 `backend/eval/*_report.json`。

## 1 研究问题与证据链

| 编号 | 研究问题 | 主要证据 | 状态 |
|---|---|---|---|
| RQ1 | 检索阶段加入重排（rerank）是否改善排序质量？ | `eval/run_eval.py` 的「不重排 / 重排」对照 | ✅ 离线完成 |
| RQ2 | 程序化校验能否识别引用/数值错误，同时避免误杀正常答案？ | `eval/critic_eval.py`，46 条人工构造样例 + 2 条已知盲区 | ✅ 离线完成 |
| RQ3 | 多角色状态机的计划是否决定 Agent 工具执行，Critic 反馈能否驱动修订？ | `tests/test_agent.py` + `eval/agent_eval.py`（离线与线上） | ✅ 离线 + 线上完成 |
| RQ4 | 版本 diff 与 Future Work 抽取能否支撑「论文演进」分析？ | v1↔v7 案例 + 541 页长书/扫描件解析证据 | ✅ 案例级完成 |

当前论文级证据的边界：**没有做人工用户研究，也没有完成「普通 RAG vs Guard Prompt vs Guard+程序校验」的回答级对照实验**。这两项在 §6 明确列为后续工作，不用离线数字替代。

## 2 数据集与构造

| 数据集 | 位置 | 规模 | 用途 | 标签来源 |
|---|---|---|---|---|
| 官方测试 PDF | `pdf/` | 4 份（v1、v7、v1_img、541 页长书） | 解析/OCR/版本 diff/长文档 | 赛题提供 |
| 检索 QA 集 | `eval/qa_set.json` | 12 个英文问题 | 检索 recall/MRR/nDCG | 人工给出 answer span → 金标页码 |
| 校验基准 | `eval/critic_cases.json` | 46 条答案 + 2 条盲区探针 | verify/Critic 的 pass/warn/fail | 人工按当前校验策略标注 |
| Agent 任务集 | `eval/agent_tasks.json` | 12 个任务（2 个多步） | 工具选择、顺序、参数完整性 | 人工给出期望工具序列 |
| OCR 证据 | `baseline/ocr_check.json` | 4 份 PDF | 确认扫描件确实走 OCR、矢量件不走 OCR | 解析器运行日志 |

校验基准的构造说明：`critic_cases.json` 中每条样例包含 **答案 + 少量检索片段（hit set）**，标签写在 `expected_verify_status` / `expected_critic_status`。覆盖 6 类硬错误（引用越界、编造数值、标错片段、无引用数值等）和 4 类正常/豁免情况（年份、页码、列表编号、数值等价写法、证据不足）。这是**实现级一致性测试**，不等价于真实模型输出分布，不能当成完整的 RAG 评测。

## 3 实验设置与指标

### 3.1 运行模式

- 检索评测：离线 sparse 检索；本次运行中 dense 向量不可用，脚本打印「检索降级为纯 sparse」。重排使用离线关键词重排（`RERANK_MODEL` 为空），无 API key 依赖。
- 校验评测：离线执行 `verify.verify_answer` 与 `critic.critique`，不调用 LLM。
- Agent 评测：默认离线规则规划（CI）；`--live` 调用真实 API，经 AgentStateMachine（Planner→Executor→Writer→Critic）执行。本次已运行 live，结果在 `eval/agent_eval_report_live.json`。
- 线上回答级对照：未运行，原因与后续计划见 §6。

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
- 「平均计划步数」取初始计划步数；线上由 PlannerAgent（LLM，必要时规则兜底）产生。
- 离线成功只说明「规则规划器 + 计划执行」的规划/顺序层面；线上成功说明工具选择/顺序和 Critic，不代表答案正确性。

## 4 结果

### 4.1 RQ1：rerank 消融（12 个问题，v7，离线 sparse）

| 指标 | 不重排 | + 关键词重排 | 变化 |
|---|---:|---:|---:|
| recall@5 | 1.0000 | 1.0000 | 0 |
| recall@10 | 1.0000 | 1.0000 | 0 |
| MRR | 0.7736 | **0.8819** | **+0.1083** |
| nDCG@5 | 0.7873 | **0.8275** | **+0.0402** |

解读：在 top-5 召回已经饱和的情况下，重排主要改善的是「金标页排在更靠前的位置」（MRR/nDCG），而不是 recall。由于 dense 未参与，这是 **sparse + 关键词重排** 的结论，不能外推到 dense 或 cross-encoder。

复现：`cd backend && python eval/run_eval.py`（产出 `eval/eval_report.json`）。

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

结论：这条链接（verify + Critic）能做到的是**可复核的引用/数值一致性约束**，不是语义级防幻觉。报告里必须按这个范围表述。

复现：`cd backend && python eval/critic_eval.py`（产出 `eval/critic_eval_report.json`）。

### 4.3 RQ3：多角色 Agent 任务评测（离线规则 + 线上 LLM）

| 指标 | 离线规则（CI） | 线上 LLM（本次运行） |
|---|---:|---:|
| 任务数 | 12 | 12 |
| 成功数 | 12 | 12 |
| 任务成功率 | 1.0000 | 1.0000 |
| 多步任务数 | 2 | 2 |
| 多步成功率 | 1.0000 | 1.0000 |
| 平均计划步数 | 1.17 | **1.75** |

说明：线上评测让 AgentStateMachine 的 PlannerAgent 真正规划（有 API Key 时走 LLM），再按 `planner → executor → writer → critic` 执行；12 条任务的 `plan_source` 均为 `llm`，Critic 结果为 9 个 pass、3 个 warn、0 个 fail。线上平均初始计划步数 1.75（离线规则 1.17），表明 LLM 在复杂请求上确实给出了多步计划（例如 4 步），并非把规则序列固定为 1 步。但这是一次 12 任务的小样本运行，失败/波动未做重复采样；任务成功只衡量工具选择/顺序和 Critic，不等价于答案正确性。复现：`python eval/agent_eval.py --live`（需要 `.env` API key 和已入库论文；产出 `eval/agent_eval_report_live.json`）；离线 CI 入口仍为 `python eval/agent_eval.py`（产出 `eval/agent_eval_report.json`）。**注：以上 12/12 为固定 Planner→Executor 路径的历史结果；当前代码在有 API Key 时默认走 ReAct Function Calling 多轮路径，需联网重新运行 `--live` 验证，未重跑前不将旧数字外推到 ReAct 路径。**

### 4.4 测试与工程证据

- `pytest tests -q`：**113 passed**（分组见 `VERIFY.md`）。
- 前端 build 与 GitHub Actions 通过；测试优先读取仓库 `pdf/`，CI 无需本地 `backend/papers`。
- OCR / 解析证据：`baseline/ocr_check.json`（v1/v7 不走 OCR；v1_img 15/15 页走 OCR；541 页书仅 4 页走 OCR，说明触发器按页面而非整篇判定）。
- v1↔v7 版本 diff 实测：摘要 BLEU 41.0→41.8、参考文献 36→40（新增 6、删除 2）；这是解析与对齐链路的案例级证据。

## 5 误差分析与已知局限

1. **校验范围**：只验证引用编号范围、数值在片段中的存在性与标错片段，**不做语义蕴含**；数值按归一化精确匹配，不支持单位换算；因此「语义编造」与「混合回答中的无引用数值」仍会漏检（见 4.2 探针）。
2. **检索引擎**：离线结果是 sparse-only；dense 缺失时脚本明确降级；关键词重排对同义词/跨语言不敏感。
3. **任务规模**：12 条 QA、12 条 Agent 任务、46 条校验样例，样本小，没有置信区间、重复采样或显著性检验。
4. **领域/语言**：检索 QA 为单篇英文论文，缺少跨学科和中文论文的独立评测；不能声称「任意学科」都达到同样指标。
5. **Agent**：线上 12 任务已运行，但只有一次、固定任务集，未重复采样；成功标准是工具选择/顺序 + Critic 非 fail + 答案非空，不衡量答案正确性；Critic 有 3 个 warn，语义正确性仍未判定。
6. **解析**：扫描件 OCR 仍会有英文空格缺失；公式/复杂表格的 LaTeX/结构化还原有限；这些会影响下游检索/图谱，需要在论文处理流程中人工复核。
7. **基准性质**：46 条校验样例是按当前策略人工构造的实现一致性测试，存在「按策略写样例」的构造效度风险；真实模型输出的分布、误杀率与跨模型稳健性仍需独立标注集验证。
8. **前端与交互**：未接入 vue-tsc 类型检查与 ESLint（CI 仅有 vite build）；中英联动滚动按滚动比例同步而非段落锚点；PDF 阅读器只渲染 canvas、未启用文本层，不能划选文本。性能方面已补 `bench_perf.py` 与 `docs/PERFORMANCE.md`：541 页长书解析为真实文档实测，图谱为合成论文集合的后端图计算基准；**前端 ECharts 渲染帧率、多文档并发压测与重复采样仍缺**，合成数据不外推为真实论文图谱。

## 6 效度威胁（Threats to Validity）

- **构念效度**：用「引用/数值一致」近似「回答可信」是不完整的；语义正确性与答案完整性未被自动指标覆盖。
- **内部效度**：检索指标来自单一 v7 文档、单一 QA 集；校验指标依赖人工标签与当前策略；离线 Agent 评测依赖规则规划器，线上 Agent 为单模型单次运行。
- **外部效度**：缺少跨领域、跨语言、多用户样本；OCR 扫描件、541 页书只作为系统稳定性案例，不作为统计结论。
- **结论效度**：N 小、无统计检验；rerank 的提升可能来自关键词重排对该 QA 集的偏置，需要更大数据集复核。

因此本文的可引用结论限定为：
> 在单篇论文的 12 条检索问题上，离线关键词重排提高了排序质量（MRR 0.7736→0.8819）；程序化校验在 46 条人工样例上按既定策略达到 100% 状态一致，但存在两类明确盲区；多角色 Agent 在 12 个任务上线上 12/12 成功（初始计划平均 1.75 步，离线规则为 1.17 步），但未验证答案语义正确性。

## 7 后续实验（优先级）

1. **回答级三组对照**（最高优先）：同一批问题分别跑「普通 RAG / 只加 Guard Prompt / Guard+verify」，用 qwen-plus 生成，人工或双人标注核对引用与数值，报告幻觉率、拒答率、引用有效率。建议至少 20 题 × 3 条件 × 3 次采样，并报告均值/方差。
2. **线上 Agent 重复评测与答案判定**：在已运行的 12 任务上重复采样、报告均值/方差，并增加人工正确性判定；当前 success 只覆盖工具/顺序/Critic/非空，不覆盖答案语义正确性。
3. **跨领域/中文样本**：补 2–3 篇非 CS 或中文论文，重复 RQ1/RQ2/RQ3。
4. **语义校验**：接入 NLI/LLM judge，针对 4.2 的两个盲区做消融；在没做之前，不宣称语义级防幻觉。
5. **用户研究**：5–10 位研究生，10 个问题，比较通用 RAG 与本系统，收集 trust / traceability / usefulness 评分与开放反馈。

## 8 复现命令

```cmd
cd backend
.venv\Scripts\python.exe -m pytest tests -q          :: 113 passed
.venv\Scripts\python.exe eval\run_eval.py            :: 检索 + rerank 消融
.venv\Scripts\python.exe eval\critic_eval.py         :: 校验基准
.venv\Scripts\python.exe eval\agent_eval.py          :: Agent 离线规划
.venv\Scripts\python.exe eval\agent_eval.py --live   :: 线上全链路（需 API key）
```

## 9 相关文件

- 数据集：`backend/eval/qa_set.json`、`critic_cases.json`、`agent_tasks.json`
- 报告：`backend/eval/eval_report.json`、`critic_eval_report.json`、`agent_eval_report.json`（离线）、`agent_eval_report_live.json`（线上 12/12、平均 1.75 步）
- 解析/OCR 证据：`baseline/ocr_check.json`
- 相关工作定位：`docs/RELATED_WORK.md`
- 测试清单：`VERIFY.md`；答辩口径：`docs/DEFENSE.md`
