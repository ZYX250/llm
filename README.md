# 科研助手 Agent 应用系统

面向前沿学术研究与论文写作场景的全栈式科研助手 Agent 系统，覆盖赛题要求的**六大命题功能模块**。
支持 PDF 多模态细粒度解析、抗幻觉 RAG 问答、版式感知双语阅读、论文检索追踪、引用图谱与综述、学术写作与可视化 Copilot。

## 首次运行（自动初始化环境）

提交包按规范不包含 `.venv`、`node_modules` 和 `.env`（体积大、机器相关或含密钥），但 `start.py` 已内置首次初始化逻辑：

- 解压后直接运行 `python start.py`；若 `backend/.venv` 不存在，会自动创建虚拟环境并执行 `pip install -r backend/requirements.txt`；
- 若 `frontend/node_modules` 不存在，会自动执行 `npm install`；
- 若 `backend/.env` 不存在，会从 `backend/.env.example` 复制一份，请再填入自己的 `DASHSCOPE_API_KEY`。

首次初始化需要联网，耗时取决于网络，通常数分钟；检测到已有环境时会自动跳过。也可以双击 `setup_env.bat` 或运行 `python start.py --setup-only` 只做初始化，完成后再运行 `python start.py` 启动。

前置环境：Python 3.11.x、Node.js 22+（本项目在 Python 3.11.9 / Node v26.8.1 上验证）。

## 技术栈
- **后端**：Python + FastAPI，模块化设计（LLM 封装 / PDF 解析 / 混合检索 RAG / 图算法 / 数据可视化 / arXiv 检索 / 领域追踪 / GitHub 校验 / Agent ReAct 编排）
- **检索/重排**：TF-IDF + DashScope Dense + RRF 定序；**真实 cross-encoder `qwen3-rerank`**（DashScope API，失败/无 Key 自动降级关键词重排）
- **抗幻觉**：引用白名单 + 逐句数值回查 + **语义级核验（LLM-as-judge）**；带 `[n]` 的句子逐条判断“支持/无依据/矛盾”，矛盾或严格模式下的无依据会拒答；无 Key 时自动跳过
- **前端**：Vue 3 + Vite + **TypeScript**（`lang="ts"` 组件 + `.ts` 共享模块）+ ECharts（本地化）+ PDF.js（原版 PDF 渲染，连续滚动按需渲染）+ **本地化 KaTeX**；`vue-tsc` 类型检查 + ESLint
- **Agent**：OpenAI 兼容 **Function Calling**（`llm.chat_message(tools=…)`）+ 多轮 ReAct 动态规划（研究类请求首轮 `tool_choice=required`，观察工具结果后继续调用或收敛），无 API Key / 异常时自动回退固定 Planner→Executor 流程
- **大模型**：阿里云百炼 DashScope（通义千问 qwen-plus + text-embedding-v3 + qwen3-rerank）

## 目录结构
```
llm_competition/
├── start.py             # 一键启动（后端+前端同时拉起，Ctrl+C 停止；首次自动初始化环境）
├── setup_env.bat        # 可选：只初始化 Python/前端环境，不启动服务
├── pack.ps1             # 打包提交 ZIP（排除 .env/.venv/node_modules/缓存/_old，含泄漏检查）
├── deploy_server.sh     # 可选：云服务器(Ubuntu)一键部署：nginx 反代 + systemd 自启
├── deploy_demo.ps1      # 本地 Windows 一键演示（含 ngrok 隧道，适合现场答辩）
├── README.md
├── docs/                # 评审相关证据文档（EVALUATION / EVIDENCE_INDEX / RELATED_WORK / INNOVATION / PERFORMANCE / VALIDATION / USER_STUDY_PROTOCOL；内部 DEFENSE/VIDEO_SCRIPT/旧 TECHNICAL 摘要仅仓库保留）
├── doc/                 # 技术文档 v4（PDF 30 页）：Technical_Document.pdf（主文档）+ Technical_Document_v4.docx/.md；v3 归档为 Technical_Document_v3.pdf/.docx（代码包只带最新 PDF）
├── backend/
│   ├── main.py            # FastAPI 应用与全部路由（含持久化/异步解析/Agent多步）
│   ├── llm.py             # 大模型封装（含磁盘结果缓存）
│   ├── pdf_parser.py      # PDF 多模态细粒度解析（矢量/OCR/标题树/表格/公式/参考文献/分块，支持进度回调）
│   ├── vectorstore.py     # 向量库 + 稀疏&Dense双路检索，RRF 融合定序(RAG)
│   ├── graph_engine.py    # 引用图谱 + PageRank/中介中心性挖掘基石论文
│   ├── viz_engine.py      # CSV 数据可视化 + 学术 Figure Caption + pgfplots/TikZ 矢量脚本导出
│   ├── arxiv_engine.py    # arXiv 检索（支持按时间排序）+ 个性化推荐
│   ├── github_engine.py   # GitHub REST API 真实校验（存在性/star/license/归档）
│   ├── tracker.py         # arXiv 领域定时追踪（后台线程 + 持久化收件箱）
│   ├── idea_validation.py # Future Work 旧 idea 程序化校验（时间线 + 相似度）
│   ├── tool_schemas.py    # Function Calling 工具 schema
│   ├── agent.py           # ReAct Function Calling 多轮循环 + Planner→Executor→Writer→Critic 状态机，token 流式
│   ├── planner.py         # 任务规划（规则 / LLM JSON，参数化步骤）
│   ├── critic.py          # 最终回答校验（引用 / 数值 / 目标覆盖）
│   ├── rerank.py          # 两阶段检索重排（qwen3-rerank cross-encoder，关键词兜底）
│   ├── requirements.txt
│   ├── verify.py          # 抗幻觉程序判定（引用白名单 + 逐句数值回查 + 拒答）
│   ├── semantic_verify.py # 语义级抗幻觉（LLM 裁判；带引用句子→支持/无依据/矛盾）
│   ├── tests/             # pytest：124 条（解析 / 检索 / 版本 / Agent / Critic / 端点 / 评审只读等）
│   ├── eval/              # qa_set / critic_cases / agent_tasks 与离线评测脚本
│   ├── .env               # 配置 DASHSCOPE_API_KEY（必需，从 .env.example 复制）
│   └── papers/            # 论文落盘目录（parse.json + meta.json 持久化）
└── frontend/
    ├── src/App.vue        # 外壳（侧栏导航 + 模块路由 + 桌宠）
    ├── src/components/    # 组件化：HomeView / LibraryView / QaView / ReadView / SearchView /
    │                      #          GraphView / InsightView / WriteView / PdfReader / PetWidget
    ├── src/api.ts         # 统一请求 / SSE / 转义工具（TypeScript）
    ├── src/store.ts       # 跨模块共享状态（papers / 当前视图 / QA 请求）
    ├── src/markdown.ts    # Markdown 子集 + KaTeX 公式渲染
    ├── src/theme.css      # 全局主题样式
    ├── tsconfig.json      # TypeScript 配置（组件脚本为 lang="ts"）
    ├── vite.config.js     # /api 代理到 8000
    ├── public/echarts.min.js  # ECharts 本地化（离线可用）
├── public/katex/          # KaTeX 0.16.9 本地化（CSS/JS/字体；不再依赖 CDN）
    └── index.html         # 引用本地 ECharts 与本地 KaTeX（渲染公式）
```

## Docker 一键部署（评审环境推荐）

```cmd
copy backend\.env.example backend\.env   :: 填入 DASHSCOPE_API_KEY
docker compose up --build
```

- 前端：`http://localhost:5173`（nginx 托管，`/api` 反向代理到后端）
- 后端：`http://localhost:8000`（`/docs` 接口文档）
- 数据持久化在 `backend/papers/` 与 `backend/.cache/`（挂载卷），重启不丢文献库
- 健康检查：`GET http://localhost:8000/` 返回 `{"status":"running", ...}`

CI（GitHub Actions）：`.github/workflows/ci.yml` 跑 ruff + pytest + 离线评测（检索/校验/Agent）+ 前端 `vue-tsc` / ESLint / build；后端开发依赖见 `backend/requirements-dev.txt`，代码规范见 `backend/.ruff.toml`。

## 启动步骤

### 步骤 0：配置 API Key（首次必做）
首次运行 `start.py` 会自动从 `backend/.env.example` 生成 `backend/.env`；也可以手动执行：
```cmd
copy backend\.env.example backend\.env
```
然后编辑 `backend\.env`，把 `DASHSCOPE_API_KEY=` 后面填上百炼 API Key。
`.env` 已被 `.gitignore` 排除，既不进仓库、也不进打包 ZIP。

> 可选增强（默认开启，需 API Key）：`RERANK_MODEL`（默认 `qwen3-rerank`；设空可关闭 cross-encoder）、`SEMANTIC_VERIFY`（默认 `1`，语义核验 LLM 裁判）、`SEMANTIC_STRICT`（默认 `1`，unsupported 是否拒答）、`SEMANTIC_VERIFY_MODEL`（默认同对话模型）。无 Key/失败时自动降级，不影响主链路。

### 方式一：一键启动（推荐）
```cmd
python start.py
```
自动拉起后端(8000) + 前端(5173)，就绪后访问 `http://localhost:5173`，按 `Ctrl+C` 停止。

### 方式二：两个终端
**后端**（必须先进入 `backend` 目录，否则会报 `Could not import module "main"`）：
```cmd
cd backend
.venv\Scripts\activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
接口文档：`http://127.0.0.1:8000/docs`

**前端**（`frontend` 目录）：
```cmd
cd frontend
npm run dev
```
访问：`http://localhost:5173`

### 方式三：只启动后端
前端已经在跑、只想重启后端时，直接双击项目根目录的 `start-backend.bat`（或执行 `.\start-backend.ps1`）。
脚本会自动切到 `backend` 目录、调用虚拟环境里的 python，并在启动前检查 8000 端口是否被占用。
加 `-NoReload` 可关闭热重载（答辩演示用，启动更快更稳）：

```powershell
.\start-backend.ps1 -NoReload
```

### 常见启动错误
| 现象 | 原因 | 处理 |
|---|---|---|
| `Error loading ASGI app. Could not import module "main"` | 在项目根目录执行了 `uvicorn main:app`，而 `main.py` 在 `backend\` 下 | 先 `cd backend`，或直接 `python start.py` / `start-backend.bat` |
| 启动时 `[Errno 10048] address already in use` | 上次加载失败的 uvicorn 未退出，以 `Bound` 状态占着 8000 | `Get-NetTCPConnection -LocalPort 8000` 查 PID，再 `Stop-Process -Id <PID>` |
| 前端代理报 `ECONNREFUSED 127.0.0.1:8000` | 后端仍在启动阶段（读元数据、后台重建向量索引） | 等控制台出现 `Application startup complete` 和 `[恢复] 向量索引就绪`，通常 10 秒内 |

> 首次运行会自动执行 `.venv` 创建、`pip install -r backend\requirements.txt`、`npm install` 与 `.env` 复制；检测到已有环境会自动跳过。网络受限时可参考「首次运行（自动初始化环境）」手动执行。`.env` 中配置 `DASHSCOPE_API_KEY` 后，问答、翻译、语义核验和 Agent 等 AI 功能才能完整使用。

## 六大功能模块（对应赛题）
| 模块 | 界面 Tab | 后端接口 | 说明 |
|---|---|---|---|
| 模块一 · PDF管理与细粒度解析 | 📁 文献库 | `/upload` `/parse/{id}/status` `/papers/{id}/parse` | 批量上传、**异步解析+进度条**、语义去重、扫描件OCR、标题树/表格/公式/参考文献 |
| 模块二 · 抗幻觉知识问答 | 💬 智能问答 | `/qa` `/qa/stream` | 混合检索 RAG（RRF 融合定序）+ 程序判定(verify) 抗幻觉 + 流式回答 + `[1][2]` 溯源编号 + **置信度分级** |
| 模块三 · 版式感知阅读翻译 | 📖 双语阅读 | `/papers/{id}/read` `/papers/{id}/cite/{n}` `/translate` | 连续滚动阅读、标题树导航、中英对照联动滚动、**正文 [n] ↔ References 双向跳转**、KaTeX 公式与表格渲染、PDF 连续懒加载 |
| 模块四 · 论文检索追踪 | 🔍 检索追踪 | `/search/arxiv` `/ingest/arxiv` `/tracking/*` `/github/check` | arXiv 检索、**GitHub API 真实校验**（stars/license/归档）、**按论文名/参考文献自动下载入库**、**领域追踪定时抓取**、个性化推荐、结果画像 |
| 模块五 · 引用图谱与综述 | 🕸 引用图谱 | `/graph` `/graph/summary` `/graph/idea-validation` | 引用拓扑图(ECharts)、**引用含金量过滤（剔除应付式引用）**、基石/衍生论文、PageRank影响力条、综述+Future Work、**旧 idea 程序化校验（时间线+相似度）** |
| 模块六 · 写作与可视化 | ✍️ 写作Copilot | `/writing/*` `/viz/csv` `/translate` | 无幻觉论文框架、TikZ/Mermaid/Graphviz脚本、CSV图表+Caption+一键导出 pgfplots/TikZ 矢量脚本、翻译 |

## 系统架构
```
┌─────────────────────────────────────────────────────────┐
│  前端 Vue3 (localhost:5173)                              │
│  文献库 · 问答 · 阅读 · 检索 · 图谱 · 写作 · Agent对话     │
└───────────────┬─────────────────────────────────────────┘
                │ /api (vite 代理)
┌───────────────▼─────────────────────────────────────────┐
│  FastAPI (localhost:8000)                                │
│  /upload → 后台线程解析 → 进度 /parse/{id}/status         │
│  /qa → 混合检索(RAG) → 溯源锚点+置信度                    │
│  /graph → 引用图谱 → 基石/衍生 → 综述/Future Work         │
│  /agent/chat → 多步工具编排（逐步执行）                   │
└───────┬──────────────────┬───────────────┬───────────────┘
        │                  │               │
        ▼                  ▼               ▼
    PDF解析引擎       向量库(RAG)      大模型(DashScope)
    pdf_parser       vectorstore          llm
    (OCR/表格/公式)   (稀疏+Dense, RRF)   (缓存/护栏/翻译)
```

## 工程优化亮点
- **向量库持久化**：论文解析结果与元数据落盘到 `backend/papers/*.json`，重启自动恢复，不丢失文献库与图谱。
- **LLM 结果缓存**：`llm.py` 内置磁盘缓存（默认 7 天 TTL），重复问题/翻译直接命中，省 token、提速、防抖。
- **长 PDF 异步解析**：上传即返回，后台线程解析，前端实时进度条；541 页长文档不再阻塞接口。
- **Agent ReAct + Function Calling**：有 API Key 时默认走 ReAct（研究类请求首轮 `tool_choice=required`，强制先调工具；模型观察结果后继续调用或收敛）；Executor/Writer/Critic 状态迁移与固定 Writer 路径的最终回答 token 流通过 SSE 推送（ReAct 最终回答为分片推送）。无 API Key 或异常时自动回退固定 Planner→Executor 流程，保证离线可用与测试可复现。
- **模块四/五闭环**：论文名/参考文献自动入 arXiv 下载入库；后台线程定时追踪主题并落盘收件箱；GitHub REST API 真实校验仓库；图谱按正文 `[n]` 出现次数剔除应付式引用；Future Work 用「后续论文时间线 + embedding/词集合相似度」程序化判定是否已被解决，而非仅靠 prompt。
- **真实 cross-encoder 重排**：`rerank.py` 调用 DashScope `qwen3-rerank`（与关键词重排相同的输入对比：MRR 0.8819→0.9167、nDCG@5 0.8275→0.8485），失败/无 Key 自动降级关键词排序；环境变量 `RERANK_MODEL` 可切换。
- **语义级抗幻觉**：在引用/数值硬校验之外，新增 `semantic_verify.py`（LLM 裁判）——对带 `[n]` 的句子逐条判断支持/无依据/矛盾；矛盾与严格模式下的无依据触发拒答，无 Key 自动跳过。与程序校验共用审计字段和 Critic 反馈。
- **抗幻觉增强**：QA 系统提示加入护栏（禁止臆造、证据不足明确说明、区分事实与推测）；返回命中**置信度分级**（高/中/低）、原文锚点与“程序+语义”双层校验明细。
- **ECharts 与 KaTeX 本地化**：图表库与 KaTeX 0.16.9（CSS/JS/字体）均下载到本地，离线也能生成引用图谱和渲染公式。

## 官方测试数据集
将赛题提供的 `pdf/` 目录下文件通过「文献库」上传即可，重点覆盖：
- `1706.03762v1.pdf` —— 标准矢量双栏（文本/标题/公式/表格）
- `1706.03762v1_img.pdf` —— 图像扫描件（OCR）
- `UnderstandingDeepLearning_02_09_26_C.pdf` —— 541 页长教材（分块/索引/异步进度）

`pdf/` 保留在 GitHub 仓库供复现与证据核验，不进入提交 ZIP（`pack.ps1` 已排除）；`baseline/` 6 份解析/OCR 证据随包提交，用于评委在包内核对 baseline。

## 验证要点（对应评审）
- **Agent/工作流（35%）**：`/agent/chat` 与 `/agent/chat/stream` 默认走 **ReAct Function Calling**（`llm.chat_message(tools=…)`，研究类请求首轮 `tool_choice=required`；模型可多轮调用 `rag_qa / arxiv_search / ingest_papers / graph_review / validate_ideas / writing_copilot` 等工具，观察结果后继续规划或收敛）；无 API Key 时回退 PlannerAgent→ExecutorAgent→WriterAgent→CriticAgent 状态机（共享黑板、显式 state 事件、Critic 失败触发修订）；会话记忆落盘
- **抗幻觉 RAG**：混合检索（RRF 融合定序）+ 回答带 `[1][2]` 引用编号 + **程序判定层**（引用越界判 fail、数值无出处判 fail、误引判 warn）+ **语义核验层**（LLM judge：支持/无依据/矛盾；严格模式拒答）+ 置信度分级
- **检索重排**：真实 qwen3-rerank cross-encoder；在 12 题 v7 召回集上从关键词重排 MRR 0.8819→0.9167、nDCG@5 0.8275→0.8485；API 失败/无 Key 自动降级
- **回答级对照（pilot）**：普通 RAG → Guard 后程序化 fail 33.3%→25.0%、语义支持率 0.7727→0.8929；Guard+verify 拒答 5/12，保留答案均命中 gold span；报告 `eval/answer_eval_report.json`
- **多模态解析**：扫描件自动 OCR、标题树、公式（数学字体启发式）、表格、参考文献，长文档异步解析；阅读页用 KaTeX 渲染公式、HTML 表格原样展示
- **阅读交互**：正文 `[n]` 点击弹出参考文献并在侧栏定位；参考文献列表点击回跳正文引用页并高亮；中英双栏比例联动滚动；连续滚动 + PDF 按需懒加载
- **工程可复现**：模块化解耦（后端 21 个模块 / 前端 10 个组件 + TS 共享模块）、requirements.txt、磁盘持久化、结果缓存、本地 ECharts + 本地 KaTeX、前端 `vue-tsc`/ESLint、**124 条 pytest**
## 运行测试与打包

```cmd
cd backend
.venv\Scripts\python.exe -m pytest tests -q
```
预期 `124 passed`，覆盖解析质量、语义去重、RRF 检索、版本 diff、Future Work、rerank、Planner/Critic、Agent 状态机与 token 流式、**ReAct Function Calling 多轮循环**、评审只读端点、引用图谱、**引用含金量过滤**、**自动入库/正文引用定位**、**GitHub 校验**、**arXiv 追踪**、**旧 idea 校验**与抗幻觉引用校验。

测试优先读取仓库 `pdf/` 下的官方测试集，CI 无需本地 `backend/papers` 也能跑通。

Agent 任务成功率评测：
```cmd
cd backend
.venv\Scripts\python.exe eval\agent_eval.py
```
离线规则规划 `task_success_rate` 1.0（12/12，多步任务 2/2，平均计划 1.17 步）；`--live` 最新实测（2026-12-26，默认 **ReAct Function Calling**，12/12 `plan_source=react`）为 **8/12 成功、工具召回/顺序 12/12、2 个多步任务 1/2、平均 1.25 步**；剩余失败集中在 Critic/语义核验对最终回答的拒答，而非工具选择。固定 Planner 路径历史 12/12 报告归档为 `backend/eval/agent_eval_report_live_planner.json`；当前报告见 `backend/eval/agent_eval_report_live.json`。

## 评测与学术证据

- `docs/EVALUATION.md`：研究问题、数据集、指标、效度威胁；含 rerank 消融（离线关键词 MRR 0.7736→0.8819；真实 cross-encoder 0.8819→0.9167）、46 条程序化校验基准、ReAct live 结果、回答级对照实验、已知盲区。
- `docs/RELATED_WORK.md`：与 Self-RAG / CRAG / CoVe / ALCE / GraphRAG / PaperQA2 等工作的关系与差异化主张。
- `docs/USER_STUDY_PROTOCOL.md`：5–10 人用户研究方案（任务、SUS/NASA-TLX、知情同意、记录表）；当前为待执行方案，不虚构结果。
- 复现命令：`python eval/run_eval.py`、`python eval/rerank_eval.py`、`python eval/critic_eval.py`、`python eval/agent_eval.py`（live 加 `--live`）、`python eval/answer_eval.py`。

打提交包（自动排除 `.env`、`.venv`、`node_modules`、`.cache`、`chroma_db`、`papers`、`dist`、`pdf`、`*_old*`、`ngrok.exe`；`baseline/` 证据会随包提交；`doc/` 只带最新 `Technical_Document.pdf`，v3 归档与 v4 Word/MD 源文件留在仓库；`docs/` 只带评审相关 md，内部 DEFENSE/VIDEO_SCRIPT/旧 TECHNICAL 摘要留在仓库；打包后会回读 ZIP 做泄漏检查，命中敏感文件即报错并删除产物）：
```powershell
powershell -ExecutionPolicy Bypass -File .\pack.ps1
```

## 评审模式（只读评审账号）

设置环境变量 `REVIEWER_TOKEN` 后，服务额外开放四个**只读**端点，供评委现场核对内部决策，
普通功能（上传/解析/问答/图谱等）保持原样、不需要 token。

```powershell
# 1. 生成一个令牌（示例，可自行替换）
python -c "import secrets;print(secrets.token_urlsafe(16))"

# 2. 写进 backend\.env
REVIEWER_TOKEN=<上一步生成的串>

# 3. 正常启动，然后用浏览器/curl 带 token 访问
curl "http://127.0.0.1:8000/reviewer/info?token=<TOKEN>"
```

| 端点 | 用途 |
|---|---|
| `GET /reviewer/info?token=` | 语料规模、`dense` 是否实际启用、`RRF_K` 取值、引用判定策略、篇目清单 |
| `GET /reviewer/search?token=&query=&top_k=` | 检索明细：每条命中的论文/页码/混合分/片段，用于核对召回 |
| `GET /reviewer/qa?token=&query=` | 走完整问答链路并回传 `verify` 明细与被拒答的原始答案，用于演示抗幻觉 |
| `GET /reviewer/graph?token=` | 引用图谱每条边的 `type`（`cites` / `version`）与统计 |

未配置 `REVIEWER_TOKEN` 时上述端点返回 503（"评审模式未启用"），不泄露任何内部信息。
对外演示（隧道/公网）时把 `ALLOW_ORIGINS` 设为 `*`，服务会自动关闭 `allow_credentials`，
避免 `allow_origins=["*"]` 与凭证共用这个浏览器禁止的非法组合。

## 部署到云服务器（可选 · 公网在线演示）

本次提交的演示交付以 **2.2 演示视频**为准（视频在官网 2.2 槽位单独上传，不放进代码包/仓库；按评审组说明，提供演示视频时无需另附公网常驻地址）。若评审需要固定公网访问，可按下列步骤把服务部署到一台常开的云服务器（systemd 托管、开机自启、崩溃自愈，nginx 反代 `/api`），评委用公网地址即可访问；相关部署设计同时作为环境可复现性的工程证据保留。

前置：Ubuntu 22.04 云服务器（2 核 2G 足够，LLM 走 DashScope 云端 API 无需 GPU）；云控制台安全组放行 22 与 80 入站。

```bash
# 1. 先把本项目上传到服务器（排除本地虚拟环境与缓存；papers/ 数据会随 rsync 一起拷贝）
rsync -avz --exclude '.venv' --exclude 'node_modules' --exclude '.cache' \
  /path/to/llm_competition/ root@<服务器IP>:/opt/llm_competition/

# 2. 在服务器上以 root 执行一键部署（交互要求输入 DASHSCOPE_API_KEY，并自动生成 REVIEWER_TOKEN）
sudo bash /opt/llm_competition/deploy_server.sh
```

脚本完成后会打印：
- 评委演示地址：`http://<服务器公网IP>/`
- 评审只读模式：`http://<服务器公网IP>/api/reviewer/info?token=<自动生成的令牌>`

后端 `lifespan` 启动时自动加载 `papers/` 下已打包的论文，评委打开即有数据；服务以 systemd 托管，重启/崩溃自动恢复，无需守着。

## 团队信息

- 参赛者：赵羽翔
- 学校：马鞍山学院
- 学院：大数据与人工智能学院
- 专业：计算机科学与技术
- 联系方式：GitHub https://github.com/ZYX250/llm
