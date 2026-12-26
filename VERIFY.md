# 本地一键验证清单（VERIFY）

> 在本机依次执行以下命令，全部通过即代表改造无回归。预期输出写在各条下。

## 1. 后端测试（113 条）

```cmd
cd backend
.venv\Scripts\python.exe -m pytest tests -q
```
预期：`113 passed`（原 83 条 + ReAct 3 + GitHub 校验 6 + arXiv 追踪 2 + 旧 idea 校验 4 + 引用含金量 2 + 自动入库/正文引用定位 4 + CSV→TikZ 6 + arXiv 查询构造 3）。

注：测试优先读取仓库 `pdf/` 下的官方测试集，缺失时才回退 `backend/papers`；因此 GitHub CI 中也能完整跑通 113 条。

## 1.1 Agent 任务评测（离线 + 线上）

```cmd
cd backend
.venv\Scripts\python.exe eval\agent_eval.py
```
预期：离线规则规划 `task_success_rate: 1.0`（12/12；多步任务 2/2；平均初始计划 1.17 步）。<br>
线上全链路（需要 `.env` API Key 与已入库论文）：`python eval\agent_eval.py --live`。<br>
2026-12-18 线上实测：12/12、多步 2/2、平均初始计划 **1.75 步**，Critic 9 pass / 3 warn / 0 fail；报告 `eval/agent_eval_report_live.json`。

## 2. 前端脚本语法（可选）

```powershell
cd frontend
node sfc_check.mjs (Get-ChildItem src -Recurse -Filter *.vue | ForEach-Object { $_.FullName })
```
预期：11 行 `SFC OK ...`（App.vue + components 下 10 个组件，模板语法编译通过；`npm run build` 的模板校验环节等价）。

## 3. 前端构建（关键）

```cmd
cd frontend
npm install
npm run build
```
预期：无报错，产出 `dist/`。

## 4. 检索评测（可选）

```cmd
cd backend
.venv\Scripts\python.exe eval\run_eval.py
```
预期：`recall@5=1.0`、`recall@10=1.0`；无重排 `MRR 0.7736 / nDCG@5 0.7873`，关键词重排 `MRR 0.8819 / nDCG@5 0.8275`；产出 `eval/eval_report.json`（含 `without_rerank` / `with_rerank` / `delta`）。dense 不可用时脚本会打印降级为纯 sparse。

## 4.1 程序化校验基准（可选）

```cmd
cd backend
.venv\Scripts\python.exe eval\critic_eval.py
```
预期：`n_cases=46`，verify 与 Critic 的 `status_accuracy=1.0`、fail/warn P/R/F1 均 1.0；`known_limitations` 2 条探针为 pass（直观期望 fail），详见 `docs/EVALUATION.md` §4.2。产出 `eval/critic_eval_report.json`。

## 5. 一键启动（联调）

```cmd
python start.py          # 或 docker compose up --build
```
访问 `http://localhost:5173`，按 `docs/FRONTEND_INTEGRATION.md` §6 验收清单逐项点验。
