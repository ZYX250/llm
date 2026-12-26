# 演示视频 7 分钟演讲稿（项目对应版）

> 目标时长：**7:00**（官方要求 5–8 分钟）｜普通话讲解、MP4、≥1080p。  
> 适用现场：项目已启动，`http://localhost:5173` 可访问；文献库已有 Transformer v1、v7 与 BERT 三篇论文。  
> 本稿分三部分：**可直接照读的 7 分钟逐字稿**、**每个时段该点哪里/对应代码位置**、**录制前环境与素材准备**。  
> 原则：只剪辑等待时间，不替换或伪造结果；画面中**不要打开真实 `.env`**。

## 一、7 分钟逐字稿（可直接照读）

### 0:00–0:25　开场

各位评委好。这是我们构建的科研助手 Agent 系统。针对读论文慢、问答容易编造、文献演进难追踪，我们把 PDF 解析、抗幻觉问答、双语阅读、检索追踪、引用图谱和写作辅助做成一个闭环。这些能力共享同一套文献、页码、对话状态和校验结果。接下来七分钟，从运行环境开始，走一遍从读论文到写论文的完整流程。

### 0:25–1:05　Python 环境与启动

先看运行环境。后端使用 Python 3.11.9 的独立虚拟环境，依赖固定在 backend/requirements.txt，服务框架是 FastAPI 加 Uvicorn；前端是 Vue 3 加 Vite，依赖由 package-lock 锁定。大模型密钥只通过 backend/.env 注入，仓库里只有 .env.example 模板。首次配置安装依赖后，执行 python start.py，会同时启动 8000 后端和 5173 前端。

### 1:05–1:50　模块一：文献库

这里是文献库。库里已有 Transformer 的 v7、v1 和 BERT。再上传一份 v1，系统按内容识别出重复版本，给出正文相似度、段落变化和参考文献变化，让我选择保留、覆盖或都保留。点开细粒度解析，标题树、公式、表格、图表和参考文献都在这里；扫描件会自动 OCR，长文档则后台异步解析并回传进度。

### 1:50–2:30　模块二：智能问答

接着问关键数值：β1 和 β2 是多少？系统用 TF-IDF、Dense 向量和 RRF 做混合检索，再用真实的 qwen3-rerank 做 cross-encoder 重排。生成后先做引用和数值的程序校验，再对带引用的句子做语义核验；发现无依据或矛盾就拒答。右侧是命中的页码和片段，可以点开核对。也支持选择多篇论文做跨文献对比；如果校验没有通过，页面会给出拒答原因，而不是把不确定的答案混过去。

### 2:30–3:05　模块三：双语阅读

这里是阅读。原文、原版 PDF、中英对照三种模式都在；中英对照可以翻译本页并联动滚动。标题树能跳到任意章节，正文里的引用编号与参考文献可以互相跳转，公式用本地 KaTeX 渲染。翻译与阅读始终围绕原文页码，不牺牲溯源；公式和字体都在本地，断网也能正常渲染。

### 3:05–3:40　模块四：检索追踪

第四块是检索追踪。按关键词检索 arXiv，结果会结合 GitHub 元数据标出是否开源、是否归档，并给出推荐理由。系统还支持按论文名、arXiv 编号或参考文献列表自动下载入库；添加追踪主题后，后台会定时刷新新论文。自动入库复用上传解析链路，同样会做 OCR、去重和页级索引。

### 3:40–4:20　模块五：引用图谱

第五块是引用图谱。系统根据正文引用构建网络，先做引用含金量过滤，再用 PageRank 和中介中心性找基石论文与桥梁节点。实线表示引用，虚线表示版本关系，每条边都带有可解释的 evidence。这里还可以一键生成领域综述和前沿探索；被过滤掉的可疑引用也会单独列出，避免把装饰性引用算成影响力。

### 4:20–5:00　创新闭环（版本演进、Future Work、旧 idea）

创新闭环把版本演进、未来方向和图谱定位串起来。版本对比显示摘要和正文改了什么；Future Work 从结论里抽取原子 idea。点击“谁解决”，系统会用后续论文的时间线和相似度找候选，标出“可能已被解决”或“仍开放”，再定位回图谱。判定尽量基于程序化证据，而不是让模型凭感觉。

### 5:00–5:40　模块六：写作 Copilot

第六块是写作 Copilot。论文框架只使用库里的真实参考文献，生成 Abstract、Introduction、Related Work 等结构；拓扑脚本支持 Mermaid、Graphviz、TikZ 和 Matplotlib；上传 CSV 自动出图、写 Figure Caption，并导出可复现的 TikZ；还支持学术翻译。结果都可以直接复制，框架里的 References 也来自提供的真实文献池。

### 5:40–6:30　统一入口：ReAct Agent

最后是统一入口里的 Agent。它默认走 ReAct Function Calling，研究类请求首轮强制至少调用一个工具。输入“对比 BERT 与 Transformer”，可以看到它自己调用 rag_qa 和 graph_review，读取结果后继续生成，最后经过 Writer 和 Critic。页面上展示计划、工具步骤、角色和校验状态；每一步都通过 SSE 实时推送，校验不通过会重试或拒答。无 Key 或异常时，自动回退到固定 Planner→Executor→Writer→Critic 状态机，保证演示和离线评测可复现。

### 6:30–7:00　工程证据与收束

工程上，后端 21 个模块、47 个路由、124 条测试，CI 覆盖 ruff、pytest、离线评测和前端构建，Docker 可一键部署。真实 cross-encoder 把 MRR 提到 0.9167，语义核验和 12 题回答级对照也已完成。技术文档共 30 页，覆盖选型、集成、优化和边界；GitHub 仓库保留了完整提交历史。我们坚持宁可拒答、不编造，谢谢各位评委。

## 二、镜头、操作与项目落点

| 时间 | 画面 / 操作 | 界面与项目落点 |
|---|---|---|
| 0:00–0:25 | 浏览器停在 `http://localhost:5173` 统一入口；鼠标扫过左侧模块名 | 首页：`frontend/src/components/HomeView.vue`、`frontend/src/App.vue`；总入口说明：`README.md` |
| 0:25–1:05 | 切到终端：`backend\.venv\Scripts\python.exe --version`；打开 `backend\requirements.txt` 看几行；展示 `.env.example`（不要打开 `.env`）；执行/展示 `python start.py` 启动日志 | 环境：`README.md`「启动步骤」、`backend/requirements.txt`、`backend/.env.example`、`start.py`（Python 3.11.9；前端 `package-lock.json`） |
| 1:05–1:50 | 点「文献库」→「上传 PDF（可多选）」选 `pdf\1706.03762v1.pdf` → 等解析 → 出现「版本差异摘要」后选「保留当前版」→ 点 v7「细粒度解析」，依次看「标题树 / 公式 / 表格 / 图表 / 参考文献」 | `frontend/src/components/LibraryView.vue`；后端 `backend/pdf_parser.py`、`pdf_layout.py`、`diff_engine.py`；接口 `/upload`、`/papers/{id}/parse`、`/papers/{id}/diff/{other}` |
| 1:50–2:30 | 点「智能问答」；点预设「这篇论文的β_1/β_2超参数是多少？」或手输；点「提问」；等待流式结果；指一下「回答置信度」「引用校验」「原文溯源锚点」 | `QaView.vue`；`backend/vectorstore.py`（TF-IDF+Dense+RRF）、`backend/rerank.py`（qwen3-rerank）、`backend/verify.py`、`backend/semantic_verify.py`、`backend/critic.py`；接口 `/qa`、`/qa/stream` |
| 2:30–3:05 | 点「双语阅读」→ 选择 Attention 论文 → 点「中英对照」→ 点「翻译本页（中英对照）」→ 勾「联动滚动」；指一下公式、标题树、参考文献条；可点正文中的 `[n]` | `ReadView.vue`、`PdfReader.vue`、`frontend/src/markdown.ts`、`frontend/public/katex/`；接口 `/read`、`/translate`、`/cite/{n}` |
| 3:05–3:40 | 点「检索追踪」→ 点热门词「Transformer」→ 等待结果 → 指「附开源代码 / 推荐理由」；指「arXiv 领域追踪」与「下载入库」 | `SearchView.vue`；`backend/arxiv_engine.py`、`github_engine.py`、`tracker.py`；接口 `/search/arxiv`、`/ingest/arxiv`、`/tracker/*` |
| 3:40–4:20 | 点「引用图谱」→ 点「生成图谱」→ 指节点、边、基石论文、质量过滤；点「综述 + 前沿探索」→ 等待结果 | `GraphView.vue`；`backend/graph_engine.py`；接口 `/graph`、`/graph/summary`；性能边界见 `docs/PERFORMANCE.md` |
| 4:20–5:00 | 点「创新闭环」→ 等自动加载 → 指「版本演进」「Future Work 面板」；点「校验旧 idea」；再点某条 idea 的「谁解决」；指向候选与“可能已被解决/仍开放” | `InsightView.vue`；`backend/diff_engine.py`、`future_work.py`、`idea_validation.py`、`arxiv_engine.py`；接口 `/graph/future-scan`、`/future-work/solve`、`/graph/idea-validation` |
| 5:00–5:40 | 点「写作Copilot」→ 点「论文框架」，选示例 idea，点「生成无幻觉论文框架」（等待）；切「CSV可视化」→ 选 `demo_bleu.csv` → 展示图表 → 点「导出 TikZ」；指一下「拓扑图脚本」「学术翻译」两个 tab | `WriteView.vue`；`backend/llm.py`、`viz_engine.py`；接口 `/writing/framework`、`/writing/topology`、`/viz/csv`；CSV 样例：`demo_bleu.csv`（工作区/项目上级目录） |
| 5:40–6:30 | 点「统一入口」→ 下方 Agent 对话点预设「对比 BERT 与 Transformer」→ 点「发送」→ 等待 → 指「计划」「工具步骤」「Critic 校验」「前往使用 →」 | `HomeView.vue`；`backend/agent.py`（ReAct/状态机）、`tool_schemas.py`、`planner.py`、`critic.py`；接口 `/agent/chat/stream`；固定 Planner 归档：`backend/eval/agent_eval_report_live_planner.json` |
| 6:30–7:00 | 切到终端，展示提前跑完的 `pytest tests -q` 结果 `124 passed`；或切 GitHub README；鼠标指向测试/评测证据 | `.github/workflows/ci.yml`、`backend/tests/`（124 条）、`backend/eval/{eval_report,rerank_eval_report,critic_eval_report,answer_eval_report}.json`、`docs/EVALUATION.md`、`docs/VALIDATION.md` |

> 若不想现场上传 v1 触发去重：在 1:05 段直接展示文献库中的 v1/v7 两版，口播保持“已有 v7 与 v1 两个版本”；后续仍可在「创新闭环」看到版本差异。现场上传 v1 的做法更直观。

## 三、录制前准备（含 Python 环境）

### 3.1 先检查服务

- 已启动时直接访问 `http://localhost:5173`；终端需可见 `Application startup complete` 且浏览器能打开首页。
- 若要录启动过程：先在运行服务的终端按 `Ctrl+C`，再执行 `python start.py`；不要同时启动两个后端占用 8000 端口。
- 文献库已有 `1706.03762v1.pdf`、`1706.03762v7.pdf`、`1810.04805.pdf`（BERT）；`demo_bleu.csv` 已准备好。
- 如果现场上传 v1 后库里多了一条版本记录，录完可在文献库删除多余的 v1，保留一条 active 的版本。

### 3.2 环境命令（项目根目录）

```powershell
cd C:\Users\33072\WorkBuddy\2026-12-26-14-57-34\llm_competition_

# 查看演示环境的 Python 版本
backend\.venv\Scripts\python.exe --version

# 查看固定依赖（录制时只展示前几行即可）
Get-Content backend\requirements.txt -TotalCount 12

# 如服务尚未启动：同时拉起后端 8000 + 前端 5173
python start.py
```

**从零配置时**（录制时不一定要现场全部执行，避免等待 pip 安装）：

```powershell
py -3.11 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy backend\.env.example backend\.env
# 用编辑器把 backend\.env 的 DASHSCOPE_API_KEY 填成自己的百炼密钥
cd frontend
npm install
cd ..
python start.py
```

> 安全：不要把真实 `.env` 放到画面中；只展示 `.env.example`。前端 Node 依赖由 `package.json` / `package-lock.json` 约束。

### 3.3 录制前先预演/预跑

- `智能问答`：预演一次 β1/β2 问题，等待时间的镜头后期可剪掉；保留“回答 + 引用校验 + 原文溯源锚点”。
- `引用图谱`：预演一次「生成图谱」与「综述 + 前沿探索」；确认当前库有节点/边。
- `创新闭环`：打开页面等它完成自动加载；「校验旧 idea」会调用 arXiv，网络慢时保留结果、剪掉等待。
- `写作 Copilot`：论文框架生成约需 10–20 秒；CSV 用 [demo_bleu.csv](<C:/Users/33072/WorkBuddy/2026-12-26-14-57-34/demo_bleu.csv>) 上传（已实测 `/viz/csv` 可出图并生成 Caption）。
- `统一入口 Agent`：建议先发一次「对比 BERT 与 Transformer」，确认出现 `rag_qa`、`graph_review` 两个工具步骤和 Critic 校验；再正式录。
- 如需现场演示去重：准备 `pdf\1706.03762v1.pdf`，在文献库上传并按画面提示操作。

### 3.4 录屏参数

- 分辨率 ≥1080p，MP4，普通话，可配字幕；总时长控制在 5–8 分钟。
- 提前关闭微信/QQ/系统通知；隐藏无关标签页。
- 剪掉 API 等待、页面刷新和误操作，但不要修改系统返回的结果，也不要打开 `.env` 或展示密钥。
- 画面上尽量让“左侧模块名 + 当前结果 + 出处/校验状态”同时可见。

## 四、口径提醒

- 本项目**没有执行真实用户研究**，只有方案（`docs/USER_STUDY_PROTOCOL.md`）；视频中不要声称已完成用户研究。
- 默认 ReAct 的端到端 live 成绩是 **8/12**，工具召回/顺序是 **12/12**；固定 Planner 的 12/12 是历史归档。视频可强调“工具调用闭环”和“校验不通过会拒答”，涉及具体成绩时与技术文档/`EVALUATION.md` 保持一致。
- 语义核验是 LLM 裁判，不是独立 NLI；图表数据/截图均应为真实屏幕，不用伪造界面。
