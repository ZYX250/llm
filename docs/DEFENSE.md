# 答辩问答库（DEFENSE）

> 30 题，按 6 个评分维度分组。每题给出「30 秒回答要点 + 证据 + 被追问到底时的诚实边界」。

## A. Agent 技术深度（35%）

1. **为什么需要 Planner/Critic 而不是直接 RAG？**
   直接 RAG 无法解释「为什么选这个工具、答案凭什么可信」。本作品在有 API Key 时默认走 **ReAct Function Calling**：模型通过 `tools` schema 自主发起多轮 `tool_calls`，观察工具结果后继续调用或收敛；同时保留多角色 AgentStateMachine（PlannerAgent→ExecutorAgent→WriterAgent→CriticAgent）作为无 Key/异常回退，PlannerAgent 产出带参计划，ExecutorAgent 执行工具，WriterAgent 撰写（token 流式），CriticAgent 做引用/数值/目标四重校验并触发重写；状态迁移通过 SSE 暴露。2026-12-18 线上 12 任务在固定规划路径实测 12/12、平均初始计划 1.75 步。证据：`tool_schemas.py`、`agent.py`、`planner.py`、`critic.py`、110 条测试、`eval/agent_eval_report_live.json`。
   边界：Planner 的 LLM 精排路径需 API，离线走规则路径。

2. **Critic 如何避免误杀正常答案？**
   只校验四类硬问题：引用越界、数值无出处、未标注断言、目标未覆盖；年份/页码/行首序号/纯数字符号已豁免，且 warn 级不拒答。46 条程序化校验基准中 verify/Critic 状态一致率 1.0、fail/warn F1=1.0；已知盲区见 `EVALUATION.md`（混合回答中的未引用数值、语义越界）。证据：`verify.py` 的豁免正则、`test_critic.py`、`eval/critic_eval.py`。

3. **工具调用参数是怎么传的？**
   计划里每个 step 带 params（query/paper_ids/top_k 等），不是拼进自然语言。证据：`planner.py` TOOL_SPECS。

4. **多篇论文跨文献对比怎么保证不串味？**
   检索按 scope 限定 paper_ids，上下文带「论文+页码」编号，Critic 校验引用落在本次片段内。证据：`vectorstore.search(scope=...)`。

5. **rerank 增益来自哪一步？如何证明？**
   两阶段（召回→重排），QA 路径已调用 `rerank`（离线关键词兜底 + 预留 cross-encoder）；评测脚本输出 recall/MRR/nDCG。12 题、v7、离线 sparse 下已做对照：无重排 MRR 0.7736 / nDCG@5 0.7873 → 关键词重排 0.8819 / 0.8275（+0.1083 / +0.0402）；cross-encoder 消融为后续工作（诚实说明）。

## B. 科研创新性（25%）

6. **版本 diff 的对齐阈值怎么定？**
   摘要/正文/参考文献三层分别 difflib；参考文献按归一化 key 精确对齐，正文句子级 + 数字噪声过滤。阈值集中在 diff_engine.py，可配置。证据：v1/v7 捕获 BLEU 41.0→41.8。

7. **「谁解决」如何避免 LLM 编造引用？**
   三重判定（检索 + 时间先后 + 证据句），无证据一律「仍开放」。当前已实现 idea 抽取与 arXiv 候选检索（`POST /future-work/solve`），候选排序依赖关键词/embedding；是否真正「解决」仍需人工判断或语义匹配，已在 `EVALUATION.md` 标为后续工作。

8. **Future Work 是抽取的还是模型写的？**
   抽取：定位 Conclusion 章节 → 线索词过滤 → 并列动词原子化拆分。证据：抽出 2 条经典 idea，`future_work.py`。

9. **图谱边凭什么可信？**
   每条边带 evidence（引用边→匹配标题+命中数；版本边→arxiv_id+相似度）。证据：`test_graph_evidence.py`。

10. **创新性相对已有工作的差异在哪？**
    见 `docs/RELATED_WORK.md` 与 `docs/INNOVATION.md` 对比表：程序化抗幻觉、outline 标题树、版本段落 diff、Future Work 抽取四点是主要差异；与 Self-RAG/CRAG/CoVe/ALCE/GraphRAG/PaperQA2 的关系和边界均在其中说明。

## C. 工程质量（10%）

11. **怎么保证可复现？**
    Docker compose 一键起 + requirements 固定版本 + .env.example + 110 条 pytest + 离线评测（检索/校验/Agent）+ CI（ruff+pytest+离线评测+build）。

12. **541 页 PDF 会不会卡？**
    后台线程解析 + 分阶段进度；单栏 sort=True 不重排；已有 async parse。541 页长书已在本机实测：上传 → 解析 → 问答跑通；15 页论文解析秒级。

13. **并发上传时检索会不会被阻塞？**
    向量库重建持锁做 embedding 的旧问题已记录；当前单机规模可接受，后续把 embedding 移出锁（诚实说明）。

14. **测试覆盖哪些？**
    解析/检索/diff/idea/rerank/planner/critic/feedback/graph 九块 110 条，另有 Agent 线上 12/12（平均 1.75 步，离线规则 12/12、1.17 步）、程序化校验基准（46 条）与 rerank 消融；线上 answer-level 对照与人评待补。

15. **代码规范？**
    ruff（backend/.ruff.toml）+ 前端待 ESLint；CI 门禁。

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
    QA token 流式；Agent 使用 Planner/Executor/Writer/Critic 状态机，SSE 推送 state/step/token/replace，最终回答由 WriterAgent token 级流式；Critic 失败时先清空草稿再重写。

23. **公式怎么显示？**
    已接入 KaTeX（通过 CDN 加载，无网络时 `renderRich` 退化为纯文本）；公式内容仍为行级文本，LaTeX 结构化还原需 MinerU/pix2tex，属于后续工作。

24. **图谱交互？**
    ECharts 力导向 + 节点大小映射 PageRank + 拖拽/缩放 + 边类型（实线引用/虚线版本）；悬停显示年份/会议/中介中心性；节点颜色区分基石/衍生。

25. **错误态/加载态？**
    后端统一 ok/msg 错误契约；前端加载/空态基本覆盖。

## F. 学术价值与广度（10%）

26. **AI4S 价值在哪？**
    把「读论文」变成「证据约束的确定性工具」，抗幻觉 + 溯源 + 版本/方向追踪直接服务科研工作流。证据链不只是功能演示：110 条测试、rerank 消融、46 条校验基准、Agent 线上 12/12（平均 1.75 步）与离线 12/12 均可复现（见 `EVALUATION.md`）；同时如实声明没有人工用户研究。

27. **可推广性？**
    模块化后端 + 统一 paper.json schema + Docker 部署；局限：单机向量库/单用户，跨学科/中文论文独立评测尚未做（现有检索评测为 v7 单篇 12 题）。

28. **AI 协同与 Prompt 调优策略？（赛题 3.4）**
    诚实说明：本作品在 AI 辅助编程下完成，核心架构（解析/编排/校验）由本人设计审查，AI 承担代码生成与初稿；Prompt 策略集中在 GUARD_PROMPT 的 8 条引用/数值/注入防护与学术诚信约束、planner 的 JSON 计划 schema、verify/critic 的集合与正则判定，并用 110 条测试 + 46 条校验基准反推约束是否落地。

29. **局限性？**
    见 `EVALUATION.md` §5–6：校验只覆盖引用/数值一致性，不做语义蕴含（带正确引用但结论越界仍会漏检）；混合回答中无引用的数值句会漏检；现有检索评测为单篇 12 题 sparse-only；Agent 线上只跑了单次 12 任务（12/12，但只衡量工具/顺序/Critic/答案非空，无重复采样与答案正确性人工判定）；回答级基线对照、跨领域/用户研究尚未完成。另：公式 LaTeX/三线表、附录未单独结构化、扫描件英文空格、cross-encoder、反馈排序接入（`feedback.py::score_for` 未被检索/rerank 调用）、arXiv 入库的批量队列与失败重试；单用户与无账号鉴权（仅 `/api/reviewer/*` 有令牌保护）、单机内存向量库；前端未接 vue-tsc/ESLint、联动滚动为按比例同步而非段落锚点、PDF 模式未渲染可选中文本层。541 页长书解析与 20/50/100 节点后端图计算已补可复跑实测（`docs/PERFORMANCE.md`），但**前端渲染帧率与并发压测仍缺**，均列为后续工作；现场核验路径见 `docs/VALIDATION.md`。

30. **现场兜底？**
    演示环境异常→已提交的演示视频 + 本地一键复现脚本；解析超时→异步进度+可重试；Agent 答错→展示 Critic trace 比遮掩更得分。
