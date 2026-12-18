# 优化进展（PROGRESS）

> 目标：按评分细则把作品从 ~69 分推到 90 分档。工作目录：`llm_competition/`（工作区副本，最终同步回项目）。
> 每阶段打 git tag，回滚点：`snapshot` → `p0-done` → `p1-1` → …

## 评分对齐（目标 32 + 23 + 9 + 9 + 8 + 9 = 90）

| 维度 | 权重 | 基线估分 | 目标 | 进度 |
|---|---|---|---|---|
| Agent 技术深度 | 35% | 24–26 | 32 | P0-6 解析底座已完成；P2-1/P2-2 待做 |
| 科研创新性 | 25% | 15–17 | 23 | P1-1 diff、P1-2 抽取已完成；追踪/图谱待做 |
| 工程质量 | 10% | 6 | 9 | Docker/CI/e2e 待做 |
| 实用性 | 10% | 6 | 9 | 解析/接口已改善；在线演示待做 |
| UI/UX | 10% | 5 | 9 | 液态玻璃 + PDF.js 原版渲染 + KaTeX + 交互已补齐 |
| 学术价值 | 10% | 6 | 9 | 文档/视频待做 |

## 已完成（本轮 + 上轮）

### P0-6 结构化解析重构（backend/pdf_parser.py + pdf_layout.py）
- **标题树**：改用 PDF outline（书签），22 条真实层级（7 H1 / 12 H2 / 3 H3），带 number/parent_id。
  基线 158–170 条（含 156–168 条正文行伪 H2、7 条版权噪声）→ 现 22 条、0 噪声。
- **作者**：8 人全对（name + affiliation + email + order）。基线 authors 恒为空。
- **摘要**：只取第 1 页、在脚注/章节处截断，去除 arXiv 侧栏残留。基线摘要混入脚注。
- **表格**：过滤图片页误判的 39/33/56/48 列假表（warnings 留证），6→2 干净表；新增 table_captions（Table 1–4）。
- **图表**：新增 figures（Figure 1–5 图注 + bbox）、images（3 光栅图块）。
- **阅读顺序**：合入 pdf_layout（A3 修正版），单栏 v1/v7 保持 sort=True（与基线 diff 为空），双栏才走左→右。
- **paper.json**：统一 schema（paper.schema.json）+ build_paper_schema；_save_paper 落盘。
- **测试**：新增 test_parse_quality.py（8 条），pytest 24 → 32。

### P1-1 版本 diff（backend/diff_engine.py）
- 三层差异：摘要（句子级）/ 正文（句子级 + 数字符号噪声过滤）/ 参考文献（结构化对齐）。
- v1↔v7 实测：摘要捕获 41.0→41.8；正文 43 处实质修订（引用重编号、措辞）；参考文献 36→40（新增 6、删除 2）。
- 接口 `GET /papers/{id}/diff/{other}`；测试 test_diff.py（4 条）。

### P1-2 Future Work 抽取（backend/future_work.py）
- 从 Conclusion/Discussion 抽取未来工作句，按并列动词拆成原子 idea（一条一个可检验主张）。
- v7 实测抽出 2 条经典 idea：①「extend Transformer to other modalities」②「investigate restricted attention for images/audio/video」。
- 接口 `GET /papers/{id}/future-work`；测试 test_future_work.py（2 条）。

### P2-2 rerank 层 + 检索评测（backend/rerank.py + eval/）
- 两阶段检索的 rerank 层：离线关键词重叠兜底 + 预留 cross-encoder/gte-rerank 接入点，无模型时降级不中断。
- 检索评测脚本 `eval/run_eval.py`：12 条固定 QA（问题→answer span→gold 页），在 v7 上算 recall@5/10、MRR、nDCG@5（页面级去重）。
- 实测（离线 sparse）：**recall@5=1.0，recall@10=1.0，MRR=0.8819，nDCG@5=0.8275**，12/12 可解析；产出 eval/eval_report.json。
- 测试 test_rerank.py（4 条）。

### P2-1 Agent 升级：Planner + Critic（backend/planner.py + critic.py）
- **Planner**：`make_plan(query)` 在执行前把意图拆成有序多步工具计划（含参数与理由），规则路径离线可复现，LLM JSON 精排失败自动回退。接口 `GET /agent/plan?q=`。
- **Critic**：`critique(answer, hits, plan)` 在给出答案前做程序化复核——引用白名单 + 数值回查（复用 verify）+ 未标注引用的事实断言(warn) + 目标覆盖(warn)，输出结构化 verdict/suggestions。已接入 `/qa`、`/qa/stream`（新增 `critic` 字段）。
- Executor 使用多角色 AgentStateMachine（PlannerAgent → ExecutorAgent → WriterAgent → CriticAgent，共享黑板、显式 state 事件、Critic 失败触发修订；WriterAgent 支持 token 流式），形成「计划→执行→校验」三段可观测链路。
- 测试 test_planner.py（7 条）+ test_critic.py（5 条）+ test_agent.py（3 条）。

### P1-3/P1-4 图谱 evidence + 反馈 + 版本策略（backend/graph_engine.py + feedback.py）
- 图谱边携带 evidence（引用边→匹配到的标题+命中数；版本边→arxiv_id+相似度）；节点携带 year/venue/authors/arxiv_id；get_graph 注入解析出的元数据。
- 反馈点赞/踩：feedback.py 追加写 feedback.jsonl（幂等覆盖），接口 `POST/GET /search/feedback`；当前可查询汇总，排序加权与 idea 状态判定为后续工作。
- 版本保留/覆盖策略：`POST /papers/{id}/version`（keep/overwrite/keep_both），meta.json 记录 active/superseded_by。
- 测试 test_graph_evidence.py（3 条）+ test_feedback.py（3 条）。

### P2-3~5 工程：Docker/CI/代码规范（可复现部署）
- Dockerfile（backend/frontend 多阶段）+ docker-compose.yml + nginx.conf（SPA + /api 反代 + SSE 关缓冲）+ .dockerignore。
- CI：`.github/workflows/ci.yml`（ruff + pytest + 前端 build）；`backend/requirements-dev.txt`；`backend/.ruff.toml`。
- README 新增「Docker 一键部署」；docker-compose.yml 与 ci.yml 通过 YAML 语法校验。

### P0 前端（部分，JS 已 node --check，需本机 npm build）
- QA 页：Critic 校验展示（fail/warn 列出 issue）。
- 首页快捷操作：版本对比（/diff）、未来方向（/future-work）。
- 阅读页：引用 `[n]` 点击跳转（参考文献浮层）、划词翻译浮层、中英双栏联动滚动（可开关）。
- 已完成：PDF.js 原版渲染（`pdfjs-dist@4.10.38`，canvas，翻页/缩放/自适应）与 KaTeX 公式渲染（CDN + `renderRich`）；本机 `npm run build` 通过（18 modules，含 pdf.worker 资产）。

## 测试基线
- pytest：24 → **83 passed**（解析质量 8 + diff 4 + future_work 4 + rerank 4 + planner 7 + critic 5 + feedback 3 + graph_evidence 3 + endpoints 12 + 原有 24 + agent 3 + reviewer 6）。
- 离线可复现（不依赖 LLM/API），命令：`cd backend && .venv\Scripts\python.exe -m pytest tests -q`。
- 评测证据：`eval/eval_report.json`（rerank 消融，MRR 0.7736→0.8819）、`eval/critic_eval_report.json`（46 条校验基准）、`eval/agent_eval_report.json`（离线规则 12/12，平均 1.17 步）、`eval/agent_eval_report_live.json`（线上 LLM 12/12，平均 1.75 步，Critic 9 pass/3 warn/0 fail）；协议与效度威胁见 `docs/EVALUATION.md`，相关工作见 `docs/RELATED_WORK.md`。

## 下一步（按 ROI）
1. **P0-1~5 阅读交互**（PDF.js 原版渲染、引用跳转、联动滚动、划词翻译、KaTeX）——已完成；下一步优先公网部署（2.4）+ 演示视频（2.2）。
2. P1-3/P1-4 图谱 + arXiv 追踪/点赞/一键入库（补齐模块四、创新 10%）。
3. P2-1 Planner→Executor→Writer→Critic 多角色状态机 + P2-2 rerank（Agent 35% 主战场）。
4. P2-3~5 Docker/前端拆分/CI；P3 文档/视频/答辩。

## 关键证据文件
- baseline/baseline_parse.json（解析 before→after 指标）
- baseline/inspect_parse.json（标题树/作者/图注/表格/警告明细）
- baseline/probe_diff.json（v1↔v7 diff 样例）
- baseline/future_work.json（抽取出的 future work idea）
- baseline/ocr_check.json（扫描件 OCR 触发证据）
- eval/critic_cases.json + eval/critic_eval_report.json（程序化校验基准）
- eval/eval_report.json（检索 + rerank 消融）
- docs/EVALUATION.md（RQ/指标/结果/效度威胁）
- docs/RELATED_WORK.md（相关工作定位）
