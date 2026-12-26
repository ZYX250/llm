# 证据核验索引（EVIDENCE INDEX）

> 说明提交包内可直接复核的证据，以及另附提交材料的复核路径。
> 完整源码仓库（含 `.git` 提交历史、官方测试 PDF、`baseline/` 证据）：https://github.com/ZYX250/llm
> 评审组说明已提供 2.2 演示视频即可作为演示交付，本包不含运行期数据（`papers/`、向量库、缓存、`.env`）。

## 一、官方测试集（三套测试用例 / 四份 PDF）

| 测试项 | 文件（仓库 `pdf/`） | 用途 |
|---|---|---|
| 语义去重 / 版本 diff / Future Work | `1706.03762v1.pdf`、`1706.03762v7.pdf` | 同一论文两个版本，验证版本识别、BLEU 与参考文献增删、Conclusion idea 抽取 |
| 扫描件 OCR | `1706.03762v1_img.pdf` | 15/15 页走 OCR 的扫描版，验证图片页识别与图注/表格提取 |
| 长文档解析 / 检索 / 问答 | `UnderstandingDeepLearning_02_09_26_C.pdf` | 541 页长书，验证标题树与长文分块稳定性 |

四份 PDF 由赛题方预置（合计约 30 MB），为避免与赛题材料重复未打进 ZIP；获取路径为上述 GitHub 仓库的 `pdf/` 目录，清单与用途说明见该目录 `README.md`，包内 `docs/EVALUATION.md` §2 亦有对应记录。评委复现时启动服务后在「文献库」上传即可。

## 二、baseline 解析 / OCR 证据（已随包提交，`baseline/`，约 68 KB）

| 文件 | 内容 |
|---|---|
| `ocr_check.json` | 4 份 PDF 的 OCR 触发核对：v1/v7 不走 OCR、v1_img 15/15 页走 OCR、541 页书仅 4 页走 OCR；含 `verified_at` 与 `reproduce` 字段 |
| `baseline_parse.json`、`inspect_parse.json`、`probe_pdf.json` | v1/v7 解析基线、字段抽查与 PDF 探针记录 |
| `probe_diff.json` | 版本 diff 统计、摘要/正文变化样例、参考文献增删明细 |
| `future_work.json` | 从 Conclusion 抽出的 2 条 idea 及其来源段落 |

## 三、Git 提交历史

- 完整 `.git` 与 **54 次提交**在 GitHub 仓库；包内 `docs/COMMIT_HISTORY.txt` 是 `git log --oneline` 的导出快照，便于离线复核。
- 关键提交：`b473de6` 索引读写加锁与快照（并发解析）、`6be446e` 测试优先使用仓库官方测试集并跑通 CI、`65d9ee7` 多角色状态机与线上 Agent 评测、`c1e6012` pack 规则的早期决定（当时排除 `pdf/` 与 `baseline/`；本次提交已把 `baseline/` 证据重新纳入包内，见第二节）。

## 四、测试与评测报告（均在包内）

| 证据 | 路径 |
|---|---|
| 110 条 pytest（22 个测试文件） | `backend/tests/`；运行 `cd backend && python -m pytest tests -q` |
| 检索 / 校验 / Agent 三套评测与报告 | `backend/eval/`（3 个脚本、4 份 JSON 报告、3 个数据集） |
| CI 全链路 | `.github/workflows/ci.yml`（ruff → pytest → 离线评测 → 前端 build） |
| 评测协议、局限与效度威胁 | `docs/EVALUATION.md`（§2 数据、§5 局限、§6 效度威胁）、`VERIFY.md` |
| 性能基准（可复跑） | `backend/eval/bench_perf.py` + `bench_perf_report.json`、`docs/PERFORMANCE.md`（541 页长书实测、20/50/100 节点合成图计算） |
| 现场验证清单 | `docs/VALIDATION.md`（逐条给出现场核验路径、证据位置与真实状态） |

## 五、口径说明（避免误读）

- 线上 12/12、平均初始计划 1.75 步来自**固定 Planner 路径**的历史评测（`65d9ee7`）；当前默认路径为 ReAct（`backend/agent.py`），**该路径尚未重跑 `--live`**。现场重跑须**先备份** `agent_eval_report_live.json`（脚本会覆盖该文件，且需 API Key 与已入库论文），再执行 `python eval/agent_eval.py --live`；更轻的现场证据是展示 `/agent/chat/stream` 的 `plan_source=react` 与多轮 `step` 事件。详见 `docs/VALIDATION.md`。
- 检索指标为单篇 v7 的 12 题 sparse-only；rerank 为离线关键词版，cross-encoder 是预留接入点（`backend/rerank.py` 的 `cross_encoder_available()`）；溯源锚点到页级；未做语义蕴含校验。
- 解析与前端的已知边界（公式行级文本、复杂表格与扫描件空格、附录未单独结构化、无 vue-tsc/ESLint、PDF 模式无文本层、按比例联动滚动、反馈未接入排序、单用户与无业务鉴权）完整披露见 `docs/EVALUATION.md` §5–6 与 `docs/DEFENSE.md` §29；逐项现场核验路径见 `docs/VALIDATION.md`。
- 性能量化已补：`docs/PERFORMANCE.md` 与 `backend/eval/bench_perf_report.json`（541 页长书真实解析、合成图计算的后端耗时），但**前端渲染帧率与多文档并发压测仍缺**，不以合成数据替代。

## 六、一键复现

`cp backend/.env.example backend/.env`（填入 `DASHSCOPE_API_KEY`）→ `docker compose up --build`；详见 `DEPLOY_SERVER.md` 与 `README.md`。
