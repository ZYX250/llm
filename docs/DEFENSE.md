# 答辩问答库（DEFENSE）

> 30 题，按 6 个评分维度分组。每题给出「30 秒回答要点 + 证据 + 被追问到底时的诚实边界」。

## A. Agent 技术深度（35%）

1. **为什么需要 Planner/Critic 而不是直接 RAG？**
   直接 RAG 无法解释「为什么选这个工具、答案凭什么可信」。Planner 在执行前产出结构化计划（`GET /agent/plan`），`/agent/chat` 按计划顺序执行工具；Critic 在给出答案前做引用/数值/目标四重校验，Agent 最终回答也过 Critic（fail 自动重答一次）。证据：`planner.py`、`critic.py`、83 条测试。
   边界：Planner 的 LLM 精排路径需 API，离线走规则路径。

2. **Critic 如何避免误杀正常答案？**
   只校验四类硬问题：引用越界、数值无出处、未标注断言、目标未覆盖；年份/页码/行首序号/纯数字符号已豁免，且 warn 级不拒答。证据：`verify.py` 的豁免正则、`test_critic.py`。

3. **工具调用参数是怎么传的？**
   计划里每个 step 带 params（query/paper_ids/top_k 等），不是拼进自然语言。证据：`planner.py` TOOL_SPECS。

4. **多篇论文跨文献对比怎么保证不串味？**
   检索按 scope 限定 paper_ids，上下文带「论文+页码」编号，Critic 校验引用落在本次片段内。证据：`vectorstore.search(scope=...)`。

5. **rerank 增益来自哪一步？如何证明？**
   两阶段（召回→重排），QA 路径已调用 `rerank`（离线关键词兜底 + 预留 cross-encoder）；评测脚本输出 recall/MRR/nDCG。当前 offline 兜底 recall@5=1.0，cross-encoder 消融为后续工作（诚实说明）。

## B. 科研创新性（25%）

6. **版本 diff 的对齐阈值怎么定？**
   摘要/正文/参考文献三层分别 difflib；参考文献按归一化 key 精确对齐，正文句子级 + 数字噪声过滤。阈值集中在 diff_engine.py，可配置。证据：v1/v7 捕获 BLEU 41.0→41.8。

7. **「谁解决」如何避免 LLM 编造引用？**
   三重判定（检索 + 时间先后 + 证据句），无证据一律「仍开放」。当前抽取已实现，追踪匹配依赖 arXiv/embedding，已预留接口（诚实说明）。

8. **Future Work 是抽取的还是模型写的？**
   抽取：定位 Conclusion 章节 → 线索词过滤 → 并列动词原子化拆分。证据：抽出 2 条经典 idea，`future_work.py`。

9. **图谱边凭什么可信？**
   每条边带 evidence（引用边→匹配标题+命中数；版本边→arxiv_id+相似度）。证据：`test_graph_evidence.py`。

10. **创新性相对已有工作的差异在哪？**
    见 `docs/INNOVATION.md` 对比表：程序化抗幻觉、outline 标题树、版本段落 diff、Future Work 抽取四点是主要差异。

## C. 工程质量（10%）

11. **怎么保证可复现？**
    Docker compose 一键起 + requirements 固定版本 + .env.example + 83 条 pytest + CI（ruff+pytest+build）。

12. **541 页 PDF 会不会卡？**
    后台线程解析 + 分阶段进度；单栏 sort=True 不重排；已有 async parse。541 页长书已在本机实测：上传 → 解析 → 问答跑通；15 页论文解析秒级。

13. **并发上传时检索会不会被阻塞？**
    向量库重建持锁做 embedding 的旧问题已记录；当前单机规模可接受，后续把 embedding 移出锁（诚实说明）。

14. **测试覆盖哪些？**
    解析/检索/diff/idea/rerank/planner/critic/feedback/graph 九块 83 条，另有 Agent 任务评测（离线规划 12/12）；e2e 待补。

15. **代码规范？**
    ruff（backend/.ruff.toml）+ 前端待 ESLint；CI 门禁。

## D. 实用性与业务闭环（10%）

16. **六大模块都闭环吗？**
    六大模块均已闭环：模块三「阅读」支持分页正文 + 中英对照 + PDF.js 原版渲染 + 引用跳转 + 划词翻译 + 联动滚动（公式由 KaTeX 渲染）。

17. **官方三个测试用例表现？**
    v1/v7 去重+diff 可复现；扫描件 OCR 与 541 页长书均已实测上传、解析与问答（证据：`baseline/ocr_check.json`，扫描件 15/15 页走 OCR；`pdf/` 目录可复测）。

18. **在线演示？**
    Docker compose 部署方案已就绪，公网地址/7 天可用性需实际部署记录（诚实说明）。

19. **点赞/踩如何影响结果？**
    持久化到 feedback.jsonl，分数供检索加权；可开关可回滚。

20. **一键入库怎么实现？**
    检索结果 → 解析流水线 → paper.json → 增量向量库 + 图谱；arXiv 下载走代理（需网络）。

## E. UI/UX（10%）

21. **阅读体验做了哪些？**
    分页正文 + 中英对照 + 每页概览目录 + 字号/跳页 + PDF.js 原版渲染/翻页缩放；引用 `[n]` 跳转、划词翻译、联动滚动均可演示。

22. **流式与思考过程可视化？**
    QA token 流式；Agent 步骤条 + plan（/agent/plan）+ critic 校验；最终答案流式待补。

23. **公式怎么显示？**
    当前纯文本；KaTeX 渲染在 P0 升级项里（诚实说明）。

24. **图谱交互？**
    ECharts 力导向 + 节点大小/拖拽/缩放 + 边类型（实线引用/虚线版本）；节点大小映射 PageRank 待补。

25. **错误态/加载态？**
    后端统一 ok/msg 错误契约；前端加载/空态基本覆盖。

## F. 学术价值与广度（10%）

26. **AI4S 价值在哪？**
    把「读论文」变成「证据约束的确定性工具」，抗幻觉 + 溯源 + 版本/方向追踪直接服务科研工作流。

27. **可推广性？**
    模块化后端 + 统一 paper.json schema + Docker 部署；局限：单机向量库/单用户。

28. **AI 协同与 Prompt 调优策略？（赛题 3.4）**
    诚实说明：本作品在 AI 辅助编程下完成，核心架构（解析/编排/校验）由本人设计审查，AI 承担代码生成与初稿；Prompt 策略集中在 planner/critic/verify 的约束设计。

29. **局限性？**
    `docs/TECHNICAL.md` §8：公式 LaTeX 结构化、三线表、PDF 画布文本选择、cross-encoder、「谁解决」追踪为已知局限。

30. **现场兜底？**
    公网挂→本地录屏；解析超时→异步进度+可重试；Agent 答错→展示 Critic trace 比遮掩更得分。
