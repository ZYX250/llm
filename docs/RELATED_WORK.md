# 相关工作与定位（RELATED WORK）

> 本文不是系统性综述，只选择与「科学文献问答 + 证据校验 + 版本/方向追踪」直接相关的代表性工作，用于回答两个问题：
> 1) 本作品与已有 RAG/验证/科研工具的关系；
> 2) 哪些点是本作品的主张，哪些是已有工作的复用，哪些仍是局限。

## 1 对话与检索增强（RAG）

| 工作 | 核心机制 | 与本作品的关系 |
|---|---|---|
| Lewis et al., 2020 — RAG | 参数记忆 + 非参数检索，联合生成 | 上游基础；本作品不做端到端训练，而是在检索结果上做本地证据校验 |
| Gao et al., 2023 — RAG Survey | 检索/生成/增强/评估分类 | 用于问题定位与术语统一 |
| Asai et al., 2024 — Self-RAG | 模型学习何时检索、如何自我反思与批评 | 相近的「生成前/后检查」动机；本作品把最终校验做成**确定性程序**，以换取可复现与可审计 |
| Yan et al., 2024 — CRAG | 用轻量评估器纠正检索内容 | 同样关注「检索不可靠」；本作品侧重**引用与数值一致性**与拒答 |
| Dhuliawala et al., 2023 — Chain-of-Verification | 让模型生成验证问题并自我纠错 | 验证思路相近；本作品的 Critic 不做 LLM 自评，而是复用 verify 的集合/正则判定 |
| Es et al., 2024 — RAGAS | 自动评估 RAG 的检索与生成质量 | 评测思路参考；本作品的 `EVALUATION.md` 聚焦检索排序、校验器与 Agent，不把自动指标等同于语义正确性 |

## 2 引用、归因与事实性评测

| 工作 | 核心机制 | 与本作品的关系 |
|---|---|---|
| Bohnet et al., 2022 — Attributed QA | 评估生成答案的归因（引用）质量 | 本作品的 `[n]` 白名单与引用校验属于同一问题域 |
| Gao et al., 2023 — ALCE | 用正确性/引用召回/引用精度评测带引用生成 | 本作品的 `critic_cases.json` 借鉴其「引用质量需单独评测」的思想，但规模小且为人工构造 |
| Min et al., 2023 — FActScore | 将长文拆成原子事实并评估事实精确率 | 本作品目前只做数值/引用级别检查，未做原子事实级语义核验；这对应 `EVALUATION.md` 的已知盲区 |

## 3 科研文献工具与知识图谱

| 工作/工具 | 能力 | 与本作品的差异 |
|---|---|---|
| Skarlinski et al., 2024 — PaperQA2 | 面向科学文献的检索、写作与矛盾检测 Agent | 同样以科学文献为对象；本作品强调本地全文、**确定性引用/数值校验**、版本 diff 与 Future Work 抽取，且提交了可复现的离线评测 |
| Edge et al., 2024 — GraphRAG | 用 LLM 构建实体/社区图以做查询聚焦摘要 | 本作品的图是**引用边 + 版本边**，每条边带匹配证据；不是 LLM 抽取的实体图 |
| Elicit / SciSpace | 文献检索、表格抽取、论文对话 | 定位为通用文献研究工具；本作品是本地部署、全流程可复核的科研助手原型，二者可以互补 |
| Semantic Scholar / OpenAlex | 学术元数据与引用索引 | 本作品目前用本地参考文献解析构图；接入外部学术图是后续工作 |
| Connected Papers / ResearchRabbit | 文献相似与引用网络探索 | 本作品的图谱额外保留版本边与 evidence，并直接服务 QA/综述/未来方向 |

> 工具类产品的具体能力以各自官网与当前版本为准；这里只做定位，不做功能逐项对比的最终声明。

## 4 本作品的差异化主张

1. **确定性证据校验层**：把抗幻觉从 Prompt 约束提升为程序判定（引用白名单、数值逐句回查、标错片段提示）；用 `eval/critic_eval.py` 给出 46 条合成样例的 P/R/F1，并明确其**语义蕴含盲区**。
2. **版本感知的科研闭环**：v1↔v7 摘要/正文/参考文献三层 diff + Future Work 抽取 + 引用图谱，把「论文会演进」作为一等对象。
3. **可观测的多角色 Agent 状态机**：PlannerAgent→ExecutorAgent→WriterAgent→CriticAgent，共享黑板；Critic 失败触发 Writer 修订，最终回答 token 级流式，并通过 SSE 暴露 state/step/token/replace/final。
4. **可复现的本地评测**：110 条测试、检索消融、校验器基准、Agent 离线任务集，全部不依赖 API key 即可复现（`EVALUATION.md`）。

## 5 不声称的内容

- 不声称「语义级防幻觉」：当前校验不判断语义蕴含，带正确引用但结论越界仍会漏检。
- 不声称「跨领域 / 大规模已充分验证」：现有检索评测是单篇论文 12 题，缺少跨学科与用户研究。
- 不声称「与 PaperQA2 / Elicit / SciSpace 全面对比」：没有做统一条件下的系统对比；工具能力以官网为准。
- 不声称「完整的 GraphRAG 替代」：本作品的图聚焦引文/版本证据，不做通用实体图构建。

## 6 参考文献（供技术文档引用）

1. Lewis, P., et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. arXiv:2005.11401.
2. Gao, Y., et al. *Retrieval-Augmented Generation for Large Language Models: A Survey.* arXiv:2312.11097, 2023.
3. Asai, A., et al. *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection.* ICLR 2024. arXiv:2310.11511.
4. Yan, S.-Q., et al. *Corrective Retrieval Augmented Generation (CRAG).* arXiv:2401.15884, 2024.
5. Dhuliawala, S., et al. *Chain-of-Verification Reduces Hallucination in Large Language Models.* arXiv:2309.11495, 2023.
6. Es, S., et al. *RAGAS: Automated Evaluation of Retrieval Augmented Generation.* arXiv:2309.15217.
7. Bohnet, B., et al. *Attributed Question Answering: Evaluation and Modeling for Attributed Large Language Models.* arXiv:2212.08037, 2022.
8. Gao, T., et al. *ALCE: An Automatic Benchmark for Large Language Model Generations with Citations.* EMNLP 2023. arXiv:2305.14627.
9. Min, S., et al. *FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation.* EMNLP 2023. arXiv:2305.14251.
10. Edge, D., et al. *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* arXiv:2404.16130, 2024.
11. Skarlinski, M. D., et al. *Language agents achieve superhuman synthesis of scientific knowledge.* arXiv:2409.13740, 2024.
