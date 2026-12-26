# 答辩问答库（DEFENSE）

> 30 题，按 6 个评分维度分组。每题给出「30 秒回答要点 + 证据 + 被追问到底时的诚实边界」。

## A. Agent 技术深度（35%）

1. **为什么需要 Planner/Critic 而不是直接 RAG？**
   直接 RAG 无法解释「为什么选这个工具、答案凭什么可信」。本作品在有 API Key 时默认走 **ReAct Function Calling**（研究类请求首轮 `tool_choice=required`）：模型通过 `tools` schema 自主发起多轮 `tool_calls`，观察工具结果后继续调用或收敛；同时保留多角色 AgentStateMachine（PlannerAgent→ExecutorAgent→WriterAgent→CriticAgent）作为无 Key/异常回退，PlannerAgent 产出带参计划，ExecutorAgent 执行工具，WriterAgent 撰写（token 流式），CriticAgent 做引用/数值/语义/目标校验并触发重写；状态迁移通过 SSE 暴露。2026-12-26 默认 ReAct live 为端到端 8/12、工具召回/顺序 12/12、多步 1/2、平均 1.25 步；固定 Planner 历史 12/12 另存 `agent_eval_report_live_planner.json`。证据：`tool_schemas.py`、`agent.py`、`planner.py`、`critic.py`、124 条测试、`eval/agent_eval_report_live.json`。
   边界：Planner 的 LLM 精排路径需 API，离线走规则路径；8/12 的失败主要来自最终回答被语义/程序校验拒绝。

2. **Critic 如何避免误杀正常答案？**
   程序层只处理引用编号/数值/编号列表/标识符与日期豁免等可复核规则，warn 级不拒答；46 条程序化校验基准中 verify/Critic 状态一致率 1.0、fail/warn F1=1.0。语义层另有 LLM 裁判（`semantic_verify.py`）：带 `[n]` 句子逐条判 supported/unsupported/contradicted；contradicted 与严格模式 unsupported 拒答。边界：语义裁判不是独立 NLI，只核验带引用句子；答非所问/无引用断言仍可能漏检（`EVALUATION.md` §5）。证据：`verify.py`、`semantic_verify.py`、`test_critic.py`、`test_semantic_verify.py`、`eval/critic_eval.py`。

3. **工具调用参数是怎么传的？**
   计划里每个 step 带 params（query/paper_ids/top_k 等），不是拼进自然语言。证据：`planner.py` TOOL_SPECS。

4. **多篇论文跨文献对比怎么保证不串味？**
   检索按 scope 限定 paper_ids，上下文带「论文+页码」编号，Critic 校验引用落在本次片段内。证据：`vectorstore.search(scope=...)`。

5. **rerank 增益来自哪一步？如何证明？**
   两阶段（召回→重排），QA 路径已调用真实 qwen3-rerank cross-encoder，API 失败/无 Key 自动降级关键词；评测脚本输出 recall/MRR/nDCG。12 题、v7、离线 sparse 下：无重排 MRR 0.7736 / nDCG@5 0.7873 → 关键词重排 0.8819 / 0.8275 → qwen3-rerank 0.9167 / 0.8485；平均约 0.475 s/次。边界：仅单篇 12 题；无 dense 消融（`DEFENSE.md` §29）。

## B. 科研创新性（25%）

6. **版本 diff 的对齐阈值怎么定？**
   摘要/正文/参考文献三层分别 difflib；参考文献按归一化 key 精确对齐，正文句子级 + 数字噪声过滤。阈值集中在 diff_engine.py，可配置。证据：v1/v7 捕获 BLEU 41.0→41.8。

7. **「谁解决」如何避免 LLM 编造引用？**
   idea 抽取后，用 `arxiv_engine.idea_query` 去除泛词并按核心关键词 AND（0 结果退 OR）检索；`idea_validation` 再做时间线过滤与 embedding/词集合相似度，返回“可能已被解决/仍开放”与候选；`/future-work/solve` 返回候选论文。它只是候选证据，不等于“已证明被解决”，仍需人工判断；关键词召回的噪声与阈值边界见 `EVALUATION.md`。

8. **Future Work 是抽取的还是模型写的？**
   抽取：定位 Conclusion 章节 → 线索词过滤 → 并列动词原子化拆分。证据：抽出 2 条经典 idea，`future_work.py`。

9. **图谱边凭什么可信？**
   每条边带 evidence（引用边→匹配标题+命中数；版本边→arxiv_id+相似度）。证据：`test_graph_evidence.py`。

10. **创新性相对已有工作的差异在哪？**
    见 `docs/RELATED_WORK.md` 与 `docs/INNOVATION.md` 对比表：程序化抗幻觉、outline 标题树、版本段落 diff、Future Work 抽取四点是主要差异；与 Self-RAG/CRAG/CoVe/ALCE/GraphRAG/PaperQA2 的关系和边界均在其中说明。

## C. 工程质量（10%）

11. **怎么保证可复现？**
    Docker compose 一键起 + requirements 固定版本 + .env.example + 124 条 pytest + 离线评测（检索/校验/Agent）+ CI（ruff+pytest+离线评测+前端 typecheck/lint/build）。

12. **541 页 PDF 会不会卡？**
    后台线程解析 + 分阶段进度；单栏 sort=True 不重排；已有 async parse。541 页长书已在本机实测：上传 → 解析 → 问答跑通；15 页论文解析秒级。

13. **并发上传时检索会不会被阻塞？**
    向量库重建持锁做 embedding 的旧问题已记录；当前单机规模可接受，后续把 embedding 移出锁（诚实说明）。

14. **测试覆盖哪些？**
    解析/检索/diff/idea/rerank/planner/critic/feedback/graph 等 124 条；另有默认 ReAct live（8/12、工具召回/顺序 12/12）、固定 Planner 历史 12/12、46 条程序化校验基准、真实 cross-encoder 消融（MRR 0.8819→0.9167）与 12 题回答级三条件 pilot（Guard+verify 拒答 5/12）；用户研究仅有方案。

15. **代码规范？**
    ruff（backend/.ruff.toml）+ 前端 `vue-tsc --noEmit` 与 ESLint（`frontend/eslint.config.js`）；CI 门禁。

## D. 实用性与业务闭环（10%）

16. **六大模块都闭环吗？**
    六大模块均已闭环：模块三「阅读」支持分页正文 + 中英对照 + PDF.js 原版渲染 + 引用跳转 + 划词翻译 + 联动滚动（公式由 KaTeX 渲染）。

17. **官方三个测试用例表现？**
    v1/v7 去重+diff 可复现；扫描件 OCR 与 541 页长书均已实测上传、解析与问答（证据：`baseline/ocr_check.json`，扫描件 15/15 页走 OCR；`pdf/` 目录可复测）。

18. **在线演示？**
    按评审组说明，已提供 2.2 演示视频即可作为演示交付，本次未做公网常驻部署（如实说明）；Docker compose 本地一键复现方案与可选云服务器部署脚本均已就绪，可现场启动核验。

19. **点赞/踩如何影响结果？**
    已实现点赞/踩的落盘与汇总（`POST/GET /search/feedback`，`feedback.jsonl` 幂等覆盖）；**当前尚未接入检索/推荐排序**，排序加权是后续工作（如实说明，不把「已记录」说成「已排序」）。

20. **一键入库怎么实现？**
    已实现 `POST /ingest/arxiv`（`main.py` → `ingest_arxiv` → `_ingest_impl` → `_start_arxiv_ingest`）：支持论文名、arXiv 编号、指定论文的 `references` 列表三种输入，按 arXiv 编号优先、标题检索兜底，复用 `arxiv_engine.fetch_pdf` 与现有 upload/parse 流水线完成后台解析入库，单次数量受 `MAX_INGEST_PER_CALL` 限流。另有 `GET /search/arxiv`、`GET /arxiv/pdf`。当前边界：仅覆盖 arXiv，无批量队列与失败重试，列为后续工作。

## E. UI/UX（10%）

21. **阅读体验做了哪些？**
    分页正文 + 中英对照 + 真实标题树目录（PDF outline + `real_page`，无标题树时回退每页概览）+ 字号/跳页 + PDF.js 原版渲染/翻页缩放；引用 `[n]` 跳转、划词翻译、联动滚动均可演示。

22. **流式与思考过程可视化？**
    QA 为真 token 流式；Agent 走 ReAct 或固定状态机，SSE 推送 state/step/token/replace。固定 WriterAgent 路径是真 token 流；ReAct 最终回答按 24 字符分片推送（诚实说明）；Critic 失败时先清空草稿再重写。

23. **公式怎么显示？**
    KaTeX 0.16.9 已本地化（`frontend/public/katex/`，CSS/JS/字体），断网也能渲染；公式内容仍为行级文本，LaTeX 结构化还原需 MinerU/pix2tex，属于后续工作。

24. **图谱交互？**
    ECharts 力导向 + 节点大小映射 PageRank + 拖拽/缩放 + 边类型（实线引用/虚线版本）；悬停显示年份/会议/中介中心性；节点颜色区分基石/衍生。

25. **错误态/加载态？**
    后端统一 ok/msg 错误契约；前端加载/空态基本覆盖。

## F. 学术价值与广度（10%）

26. **AI4S 价值在哪？**
    把「读论文」变成「证据约束的确定性工具」，抗幻觉 + 溯源 + 版本/方向追踪直接服务科研工作流。证据链不只是功能演示：124 条测试、离线与真实 cross-encoder 消融、46 条校验基准、默认 ReAct live（8/12、工具召回/顺序 12/12）、回答级三条件 pilot 均可复现（见 `EVALUATION.md`）；同时如实声明没有执行人工用户研究（仅方案）。

27. **可推广性？**
    模块化后端 + 统一 paper.json schema + Docker 部署；局限：单机向量库/单用户，跨学科/中文论文独立评测尚未做（现有检索评测为 v7 单篇 12 题）。

28. **AI 协同与 Prompt 调优策略？（赛题 3.4）**
    诚实说明：本作品在 AI 辅助编程下完成，核心架构（解析/编排/校验）由本人设计审查，AI 承担代码生成与初稿；Prompt 策略集中在 GUARD_PROMPT 的 8 条引用/数值/注入防护与学术诚信约束、planner 的 JSON 计划 schema、verify/critic 的集合与正则判定，并用 124 条测试 + 46 条校验基准反推约束是否落地。

29. **局限性？**
    见 `EVALUATION.md` §5–6：程序化校验覆盖引用/数值；新增 LLM 语义裁判，但非独立 NLI、只核验带引用句子，且无引用断言/单位换算仍可能漏检；混合回答中无引用数值句仍可能漏检；检索为单篇 12 题 sparse-only，cross-encoder 也仅 12 题；默认 ReAct live 仅单次（8/12，工具召回/顺序 12/12），无重复采样与人工答案正确性判定；回答级对照仅 12 题单次 pilot，用户研究未执行；另：公式 LaTeX/三线表、附录未单独结构化、扫描件英文空格、反馈排序接入（`feedback.py::score_for` 未被检索/rerank 调用）、arXiv 入库的批量队列与失败重试；单用户与无账号鉴权（仅 `/api/reviewer/*` 有令牌保护）、单机内存向量库；vue-tsc/ESLint 与 KaTeX 本地化已补齐，联动滚动仍按比例、PDF 模式无可选中文本层，前端无单元测试。541 页长书解析与 20/50/100 节点后端图计算已补可复跑实测（`docs/PERFORMANCE.md`），但**前端渲染帧率与并发压测仍缺**，均列为后续工作；现场核验路径见 `docs/VALIDATION.md`。

30. **现场兜底？**
    演示环境异常→已提交的演示视频 + 本地一键复现脚本；解析超时→异步进度+可重试；Agent 答错→展示 Critic trace 比遮掩更得分。
