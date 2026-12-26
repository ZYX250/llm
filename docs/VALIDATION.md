# 现场验证清单（对应评委反馈）

> 用途：把"包内无法验证 / 无法现场验证"的条目，逐项给出**可当场执行的核验路径**、包内证据位置与当前真实状态。
> 状态栏中「已披露」= 承认是已知局限、列为后续工作；「待上传 / 待执行」= 尚未完成的动作，不做已完成表述。

| 反馈点 | 现场核验方式 | 包内证据 | 当前状态 |
|---|---|---|---|
| 默认 ReAct 缺最新 live 评测 | `cd backend && python eval/agent_eval.py --live --out eval/agent_eval_report_react_live.json`（或直接看 `plan_source=react` 与多轮 `step`） | `backend/eval/agent_eval_report_live.json`（8/12、工具召回/顺序 12/12）、`agent_eval_report_live_planner.json`（固定 Planner 历史 12/12） | ✅ **已重跑（2026-12-26）** |
| ZIP 无截图、UI 无法验证 | 2.2 演示视频（评审组已认可视频为演示交付）；录视频时可截 6 张关键帧存入 `docs/screenshots/` | `docs/VIDEO_SCRIPT.md` | **已录制，由作者在官网 2.2 槽位单独上传**；代码包/仓库不含视频文件，也不提供非真实界面示意图 |
| 无 vue-tsc / ESLint | `cd frontend && npm run typecheck && npm run lint && npm run build` | `frontend/package.json`、`frontend/eslint.config.js`、`.github/workflows/ci.yml` | ✅ **已接入并通过** |
| 无 cross-encoder；rerank 为关键词 | `cd backend && python eval/rerank_eval.py` | `rerank_eval_report.json`（MRR 0.8819→0.9167、nDCG@5 0.8275→0.8485） | ✅ **qwen3-rerank 已接入；API 失败自动降级** |
| 无语义级核验 | `cd backend && python eval/answer_eval.py`；`pytest tests/test_semantic_verify.py -q` | `semantic_verify.py`、`answer_eval_report.json`（vanilla→guard 支持率 0.7727→0.8929；最终拒答 5/12） | ✅ **LLM 语义裁判已接入；非独立 NLI、只核验带引用句子** |
| 无回答级对照/用户研究 | `python eval/answer_eval.py --repeat 3`；按 `docs/USER_STUDY_PROTOCOL.md` 执行 | `answer_eval_report.json` | **已做 12 题 × 3 条件 pilot；用户研究仅有方案，未执行** |
| 联动滚动按比例同步 | `ReadView.vue` 中英双栏勾选"联动滚动"后拖动任一栏，观察另一侧按滚动比例跟随 | `frontend/src/components/ReadView.vue::_syncCol` | 属实，非段落锚点，已披露 |
| PDF 模式不可选中文本 | 打开 `PdfReader.vue` 的 PDF 视图尝试划选文字 | `PdfReader.vue`（仅 `pg.render` canvas，无 textLayer） | 属实，已披露 |
| 541 页长书无量化基准 | `cd backend && python eval/bench_perf.py` 复跑 | **`docs/PERFORMANCE.md`**、`backend/eval/bench_perf_report.json` | ✅ **本次已实测**：55.45 s、峰值内存 253.5 MB、2174 chunks |
| 20+ 节点图谱无量化基准 | 同上脚本的图谱部分（`--graph-only`） | `PERFORMANCE.md` §2 | **部分**：后端 `build_graph` 已有 20/50/100 节点合成压力数据；前端渲染帧率仍缺 |
| 公式仅行级文本 / 表格与附录有限 | 上传 v7 查看 `formula_objects.latex` 字段；上传扫描件 `v1_img` 观察 OCR 空格；检查 `headings` 是否含附录层级 | `backend/pdf_parser.py`、`baseline/*.json` | 属实，已披露；`EVALUATION.md` §5.6 |
| 反馈未接入排序 | `POST /search/feedback` 记录点赞/踩，`GET /search/feedback` 查汇总；随后重复同一检索对比排序 | `backend/feedback.py::score_for`（无调用方）、`main.py:909` | 属实：只做持久化与汇总，`score_for` 未接入检索/rerank 排序，已披露 |
| 单用户、内存向量库 | `/api/reviewer/info?token=` 查看索引与融合参数；观察 `main.py` 的全局 `CACHE` / `SESSIONS` 与 `vectorstore` 单例 | `backend/vectorstore.py`（向量按篇 `.npy` 落盘）、`main.py` | 属实：无账号体系与数据隔离；Agent 会话有 `session_id` 但非多用户；已披露 |
| 无鉴权 | 对比普通业务接口与 `/api/reviewer/*`（后者需 `REVIEWER_TOKEN`） | `main.py::require_reviewer` | 属实：业务接口无用户鉴权，仅评审只读端点有令牌保护；已披露 |

## 复用说明

- 三套官方测试用例与获取路径见 `docs/EVIDENCE_INDEX.md` §1；`baseline/` 6 份证据与 `docs/COMMIT_HISTORY.txt` 已在包内。
- 本清单不替代 2.2 演示视频：交互类反馈（联动、划选、流式）以视频与现场启动的 Docker 环境核验，静态材料无法证明流畅度。
- 对「已披露」项，答辩口径是"边界清晰 + 后续工作"，不把局限表述为已实现，也不把合成压力数据表述为真实论文图谱。
