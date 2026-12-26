# 科研助手 Agent 应用系统

## 作品介绍与技术设计文档（精编融合版）

> 把论文读薄，把证据留下，把研究串成闭环

| 项目 | 内容 |
|---|---|
| 作品名称 | 科研助手 Agent 应用系统 |
| 作者 / 单位 | 赵羽翔 / 马鞍山学院 |
| 作品形态 | Web 全栈应用；支持本地一键启动与 Docker Compose 部署 |
| 作品版本 | v2.1 |
| 技术主题 | 大模型应用、RAG、Agent、学术文档理解与写作辅助 |
| 代码仓库 | https://github.com/ZYX250/llm |
| 本地入口 | http://localhost:5173（后端接口文档 http://localhost:8000/docs） |
| 提交日期 | 2026 年 12 月 |
| 文档构成 | 作品介绍六部分 + 技术设计文档精编（需求、架构、测试、AI 方案、实现映射、局限与路线） |

<!-- pagebreak -->

## 摘要

科研助手 Agent 应用系统是一款面向研究生、科研人员和论文写作者的全栈 AI 科研工作台。系统围绕“读论文—问证据—追进展—画图谱—找创新—写论文”的真实工作流，提供文献库、抗幻觉问答、版式感知阅读、检索追踪、引用图谱、学术写作与创新闭环等功能，并设置统一入口 Agent 负责多工具编排。

系统把“证据可追溯”作为核心原则：问答结果要落到论文页码与原文片段，程序化校验引用编号和数值，语义核验判断带引用的句子是否被片段支持；证据不足时系统拒答，而不是用不确定内容补全答案。检索采用 TF-IDF、Dense 向量与 RRF 融合召回，并接入真实的 qwen3-rerank cross-encoder 精排；Agent 采用 ReAct Function Calling，研究类请求首轮强制调用工具，异常时回退到固定的 Planner→Executor→Writer→Critic 状态机。

工程上，系统采用 Vue 3 + TypeScript 与 FastAPI，已实现一键启动、Docker 部署、GitHub Actions CI、124 条自动化测试，以及检索、校验、Agent 和回答级的离线/在线评测。本文档依次说明项目详情与使用方式、项目亮点、AI 测试技术落地情况、关键技术与功能界面（含运行截图），以及发表与获奖情况。

**关键词**：科研助手；RAG；抗幻觉；Function Calling Agent；引用图谱；可复现评测

## 一、项目详情及使用方式

### 1.1 项目背景

科研人员在真实研究过程中面临的困难，通常不是“找不到论文”，而是“论文太多、太长、版本多、证据散、后续难追踪”。具体表现为：

- **读得慢**：论文包含公式、表格、图注、参考文献和双栏版式，通用文本抽取容易破坏结构；同一论文的多个版本（如 arXiv v1/v7）难以区分。
- **问不准**：通用大模型缺少领域上下文，引用和数值难以核验，容易生成“看起来合理但没有依据”的答案。
- **追不全**：新论文、代码仓库、引用脉络、论文自己提出的 Future Work 分散在不同平台，研究者需要手工串联。
- **写不快**：文献框架、实验图表、Figure Caption、TikZ 脚本和跨语言润色重复劳动多，且写作内容容易引用未读过的论文。

本作品试图把上述环节放进同一个工作台：先让论文变成结构化、可检索的知识，再让回答受证据约束，最后把版本演进、未来方向、图谱定位与写作材料串成一条可复核的链路。

### 1.2 系统总览

系统采用本地优先、前后端分离的分层架构。前端使用 Vue 3、Vite 与 TypeScript，后端使用 FastAPI，模型能力通过阿里云百炼 DashScope 接入，论文文件、解析结果、向量索引、缓存与追踪收件箱保存在本地；KaTeX、ECharts、PDF.js 等静态资源本地化，降低对公网 CDN 的依赖。

![系统总体架构](work_intro_images/00_architecture.png)
*图 1 系统总体架构。系统分为前端展示、接口与编排、核心能力、模型与数据、质量保障五层；前端负责工作台交互，FastAPI 负责 REST/SSE 路由，Agent 与 RAG 等能力在服务端编排。*

系统包含六个功能模块和一个统一入口 Agent：

| 模块 | 主要能力 | 为用户解决的问题 |
|---|---|---|
| 文献库 | PDF 批量上传、自动检索入库、版本去重、细粒度解析、OCR、标题树/公式/表格/图表/参考文献抽取 | 把论文变成可检索、可定位的结构化知识，避免多版本混淆 |
| 智能问答 | TF-IDF + Dense + RRF 混合检索、qwen3-rerank 重排、引用/数值程序校验、语义核验、多篇论文对比 | 让回答回到原文页码与片段，证据不足时明确拒答 |
| 双语阅读 | 原文、原版 PDF、中英对照三种模式；标题树、引用跳转、联动滚动、KaTeX 公式 | 在不破坏版式与引用关系的前提下完成跨语言精读 |
| 检索追踪 | arXiv 检索、GitHub 开源/归档校验、推荐理由、按编号或参考文献入库、主题定时追踪 | 优先找到可复现的工作，并持续跟踪新论文 |
| 引用图谱 | 正文引用抽取、引用含金量过滤、PageRank/中介中心性、版本边、领域综述与前沿探索 | 识别基石论文、衍生论文和桥梁节点，降低“堆引用”误导 |
| 写作 Copilot | 基于真实参考文献的论文框架、拓扑图脚本、CSV 出图/Caption/TikZ、学术翻译 | 把读过的文献和实验数据整理成可编辑的写作素材 |
| 创新闭环 | 版本 diff、Future Work 原子 idea、旧 idea 校验、谁解决候选、图谱定位 | 从论文演进中发现可验证的研究机会，而不是只给泛泛建议 |
| 统一入口 Agent | ReAct Function Calling、研究类请求首轮强制工具、Planner→Executor→Writer→Critic 回退、SSE 可视化 | 用自然语言自动组合检索、图谱、阅读和写作工具 |

当前演示库中已入库两版《Attention Is All You Need》（v7 与 v1）；BERT 等其他论文可通过界面上传，用于跨论文问答、图谱与 Agent 演示。

### 1.3 使用方式

**运行环境**

- Python 3.11.9（项目使用独立虚拟环境，依赖固定在 `backend/requirements.txt`）。
- Node.js 22+（本项目在 Node v26.8.1 上验证）。
- Chrome / Edge 浏览器；如需容器化部署可使用 Docker Compose。
- 需要自备阿里云百炼 `DASHSCOPE_API_KEY`，写入 `backend/.env`。

**启动步骤**

```bat
cd backend
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env

REM 编辑 backend\.env，在 DASHSCOPE_API_KEY= 后填写自己的 Key

cd ..\frontend
npm install
cd ..
python start.py
```

启动后访问 `http://localhost:5173`；后端 API 文档位于 `http://localhost:8000/docs`。`start.py` 会同时拉起 8000 后端和 5173 前端，并在启动前检查端口，避免重复启动导致端口冲突。

也可以选择 Docker 部署：

```bat
copy backend\.env.example backend\.env
docker compose up --build
```

安全约定：`.env` 被 `.gitignore` 忽略，不会进入代码仓库和提交包；仓库只保留不含真实密钥的 `.env.example`。

<!-- pagebreak -->

**推荐演示路径**

| 模块 | 操作 / 输入 | 可以验证什么 |
|---|---|---|
| 文献库 | 点击「上传 PDF（可多选）」，选择 `pdf/1706.03762v1.pdf`，等待解析完成；查看版本差异摘要 | 同一论文的版本识别、段落级 diff、参考文献变化、保留/覆盖/都保留策略 |
| 智能问答 | 点击预设「这篇论文的β_1/β_2超参数是多少？」；查看回答、引用校验、原文溯源锚点 | β1=0.9、β2=0.98 等数值被引用片段支持；回答可点回原文页码 |
| 双语阅读 | 选择 `Attention Is All You Need`；切换「中英对照」并翻译本页；再切「原版PDF」 | 左侧原文/右侧译文、标题树跳转、引用互跳；原版 PDF 保留版式 |
| 检索追踪 | 点击热门词 `Retrieval Augmented Generation`；在下方填写主题名 `RAG 追踪` 和关键词后「添加追踪」，再点「立即刷新」 | arXiv 检索、GitHub 开源/归档标记、推荐理由；主题定时追踪与收件箱 |
| 引用图谱 | 点击「生成图谱」，查看节点、引用边/版本边、基石/衍生和 PageRank；点击「综述 + 前沿探索」 | 引用含金量过滤、PageRank 与中介中心性、领域综述生成 |
| 创新闭环 | 打开「创新闭环」，等待自动加载；点击「校验旧 idea」，再点击某条 idea 的「谁解决」 | v1/v7 版本差异、Future Work 抽取、旧 idea 的时间线/相似度校验、候选论文 |
| 写作 Copilot | 选择示例 idea，点击「生成无幻觉论文框架」；在「CSV可视化」上传 `demo_bleu.csv`，查看图、Caption 与 TikZ 导出；再体验「拓扑图脚本」「学术翻译」 | 论文框架只使用库内真实文献；CSV 自动出图、Caption、TikZ；Mermaid/Graphviz/TikZ/Matplotlib 脚本 |
| 统一入口 Agent | 如需使用预设「对比 BERT 与 Transformer」，先上传 `pdf/1810.04805.pdf`；在底部 Agent 对话中点击预设并发送 | ReAct 工具调用、计划/工具步骤/角色/Critic 状态、校验失败时的回退与拒答 |

### 1.4 典型应用场景

- **研究生开题与文献综述**：批量入库领域论文，先用引用图谱定位基石工作，再用版本差异和 Future Work 找研究缺口。
- **论文精读与组会汇报**：用双语阅读、标题树、引用互跳和原文溯源锚点快速定位证据，减少在 PDF 中来回翻页。
- **论文写作与图表制作**：框架只引用真实文献，实验数据通过 CSV 生成图表、Caption 与 TikZ，减少“引用错论文”和手工描图。
- **课题组知识库**：本地保存论文、解析结果、追踪主题和评审证据；适合小规模、高隐私或需要稳定复现的实验环境。

### 1.5 技术精编：需求与边界

技术设计文档把赛题拆成六个可验收模块：M1 上传、异步解析、OCR、标题树/公式/表格/图注/参考文献与版本去重；M2 单/多篇 RAG、`[n]`、页级锚点、置信度与拒答；M3 原文/原版 PDF/中英对照、目录与引用双向跳转；M4 arXiv 检索入库、GitHub 真实校验与领域追踪；M5 引用质量过滤、PageRank/中介中心性、综述、Future Work 与旧 idea 校验；M6 论文框架、拓扑脚本、CSV 图表/Caption、TikZ 导出与翻译。

非功能要求：回答带 `[n]`、`sources` 与校验状态，校验失败拒答；requirements、Docker、CI 与离线评测支撑复现，`.env` 不入库；SSE 流式与 Dense/重排/语义核验多级降级；长文档异步解析、按页分块（900/150）；质量由 ruff、124 条 pytest、前端 `vue-tsc`/ESLint 与 CI 保证。

边界：单机单用户、无账号/多租户；公式为行级文本、复杂表格与扫描件空格有限；翻译仅划词/当页，PDF 无文本层；检索 12 题、校验 46 条、默认 ReAct live 8/12 均为小样本；用户研究只有方案，尚未执行。

**表 2-2　官方测试用例需求映射**
| 测试对象 | 验证点 | 能力 | 证据 |
|---|---|---|---|
| v7 与 v1 | 去重/版本、差异、参考文献演进、Future Work | FR-M1-02、FR-M5-02 | `baseline/probe_diff.json`（41.0→41.8、43 处修订、36→40）、`future_work.json` |
| v1 | 双栏矢量解析：标题树/作者/表格/图注/公式/参考文献 | FR-M1-02 | `baseline/baseline_parse.json`、`inspect_parse.json`；`test_parse_quality.py` |
| v1_img | 扫描件 OCR | FR-M1-02 | `baseline/ocr_check.json`：15/15 页 OCR |
| 541 页长书 | 分块/索引/内存与耗时 | FR-M1-02、NFR-04 | `ocr_check.json`（541 页/2174 chunks/4 OCR 页）；`bench_perf_report.json`（55.45 s、0 OCR，差异见 `PERFORMANCE.md`） |
| CSV→TikZ 等 | 可视化与脚本 | FR-M6-01/02 | `tests/test_viz_tikz.py`；`/viz/csv`、`/writing/topology` |
| 自定义论文集（BERT/GPT 等） | 多文 RAG、对比、图谱 | FR-M2-01、FR-M5-01 | 接口就绪；检索评测仅单篇 v7 12 题（边界） |


### 1.6 技术精编：架构与数据流

技术文档把系统分为“前端渲染层—FastAPI 接口层—Agent 编排层—RAG 与工具层—数据持久化层”五层，后端为单体分层，便于单机评审复现。Vite/nginx 把 `/api` 转发到 FastAPI；`/qa/stream` 与 `/agent/chat/stream` 使用 SSE；业务路由默认无鉴权，`/reviewer/*` 需要 `REVIEWER_TOKEN`。Agent 默认走 ReAct Function Calling（研究类请求首轮强制调用工具，最多 6 轮），无 Key 或异常时回退 Planner→Executor→Writer→Critic。

主数据流：上传→后台解析/OCR→按页分块（900/150）→向量索引→混合检索→qwen3-rerank→构造带页码上下文→生成→verify→semantic_verify→Critic→SSE/`replace` 拒答。持久化模型如下：

**表 3-1　数据模型与持久化**
| 数据 | 位置 | 说明 |
|---|---|---|
| 元数据 | `papers/meta.json` | id→文件名/标题/页数/OCR/版本状态 |
| 解析结果 | `papers/<pid>/parse.json`、`paper.json` | 标题/表格/图注/公式/参考文献/chunks/layout/full_text；统一 schema |
| 原 PDF/向量 | `papers/<pid>/<filename>`、`vectors.npy` | PDF.js 渲染与图片裁切；向量按篇保存并校验条数/维度 |
| 会话/追踪/反馈 | `sessions.json`、`tracking.json`、`feedback.jsonl` | 单机持久化 |
| LLM 缓存 | `backend/.cache/*.json` | 默认 TTL 7 天；流式不缓存 |
| 运行态 | 进程内 `VectorStore`、`CACHE`、`TASKS`、`SESSIONS` | 启动加载元数据，向量后台重建 |

![主数据流](work_intro_images/10_tech_dataflow.png)
*图 11 主数据流（技术文档图 3-2）：上传→解析→索引→检索→生成→校验。*


## 二、项目亮点

**亮点一：回答有证据链，不是只靠提示词。** 系统把抗幻觉拆成程序判定和语义核验两层：程序层检查引用编号范围、数值是否在片段中、是否存在未引用数值；语义层让 LLM 裁判判断带引用的句子是否被片段支持。校验不通过时系统拒答并说明原因。相比“请勿编造”的 System Prompt，这一机制把可信性变成可以测试、可以观察的行为。

**亮点二：检索排序经过真实 cross-encoder 验证。** 系统并非用关键词规则模拟重排：在 12 个问题、同一召回集上，MRR 从稀疏检索的 0.7736 提升到关键词重排的 0.8819，再提升到真实 qwen3-rerank 的 0.9167；nDCG@5 从 0.7873 提升到 0.8275，再到 0.8485。指标和评测脚本均可在仓库中复跑。

**亮点三：把六个模块串成完整科研闭环。** 系统不是六个互不相干的 Demo：版本 diff 产生 Future Work，Future Work 可通过时间线与相似度判断“仍开放/可能已解决”，再通过引用图谱定位相关工作，最终把证据转成论文框架、拓扑图或 CSV 图表。用户可以在同一套论文库和同一组证据上完成从阅读到写作的流程。

**亮点四：版本级、研究机会级的论文理解。** 对同一论文的 v1/v7，系统做段落级 diff，显示正文相似度、段落增删改和参考文献变化；Future Work 从结论中抽取原子 idea，而不是让模型自由“写未来方向”。这使得“论文演进分析”可以被演示和复核。

**亮点五：可执行的 ReAct Agent 与可回退的多角色状态机。** 统一入口默认使用 ReAct Function Calling；研究类请求首轮强制至少调用一个工具，模型观察工具结果后继续推理或收敛。无 API Key 或异常时回退到固定的 Planner→Executor→Writer→Critic 状态机。当前默认 ReAct 的工具召回/顺序为 12/12；端到端 8/12 的失败集中在最终回答校验，这一结果也直接指导了后续的 Writer/Critic 改进。

**亮点六：从“能演示”到“能复现”。** 项目提供一键启动脚本、Docker Compose、GitHub Actions、124 条 pytest、离线/在线双轨评测、性能基准与可核对报告；前端具备 TypeScript 类型检查、ESLint 与 Vite 构建检查。论文库、评测集、校验报告和设计边界均可在仓库中追溯，避免只展示一次“演示效果”。

## 三、AI 测试技术落地使用情况概述

本项目的 AI 测试不只检查接口是否返回 200，而是围绕 LLM 应用的三类高风险点建立测试：**检索是否找到正确证据、回答是否有证据支持、Agent 是否会正确使用工具**。系统把离线评测、运行时校验和工程自动化组合为三层测试体系。

### 3.1 测试分层与落地方式

- **代码与接口层**：使用 pytest 编写 124 条测试，覆盖 PDF 解析、文本切分、检索、版本 diff、Agent、Critic、端点行为与只读评审路径；CI 同时执行 ruff、pytest、离线评测、前端 `vue-tsc`、ESLint 和 build。
- **模型输出评测层**：提供检索 QA 集、程序化校验基准、Agent 任务集和回答级三条件对照脚本；所有评测均输出 JSON 报告，失败用例与边界条件写在 `docs/EVALUATION.md`。
- **运行时护栏层**：QA 与 Agent 链路实际调用 `verify.py`、`semantic_verify.py` 和 `critic.py`；引用校验或语义核验不通过时拒答，而不是仅把警告贴在日志里。
- **AI 作为测试手段**：语义核验使用 LLM-as-judge 判断“句子是否被片段支持”，与人工构造的 46 条校验基准互相补充；同时保留程序化判定作为稳定基线，避免完全依赖模型自评。

### 3.2 关键评测结果

| 评测对象 | 设置 / 数据 | 主要结果 | 解释与边界 |
|---|---|---|---|
| 检索重排 | 12 个 QA；同一稀疏召回集 | MRR：0.7736 → 0.8819（关键词重排）→ 0.9167（qwen3-rerank）；nDCG@5：0.7873 → 0.8275 → 0.8485 | 单篇 v7、12 题小样本；top-5 recall 已饱和，重排主要改善金标页的排名 |
| 程序化校验 | 46 条人工构造的实现一致性样例 | verify 与 Critic 的状态准确率均为 1.0000；同时记录了 2 条盲区探针 | 这是按既定策略构造的实现级验证，不等价于真实模型输出分布 |
| 语义与回答级对照 | 12 题 × 3 条件（普通 RAG / Guard / Guard+verify）pilot | Guard 使语义 claim 支持率从 0.7727 升至 0.8929；Guard+verify 拒答 5/12，保留的 7 条均命中 gold span | 12 题、单次采样、LLM 语义裁判；不能宣称真实用户效率提升 |
| Agent 工具链 | 12 个任务；默认 ReAct live；同轮对比离线规则 | 离线规则 12/12；live ReAct 工具召回+顺序 12/12，端到端 8/12 | live 为单次运行；失败主要在最终回答被 Critic/语义核验拒绝；固定 Planner 历史 12/12 已另存，不与默认路径混用 |
| 工程稳定性 | pytest + 前端检查 + 541 页长书实测 | pytest 124 passed；vue-tsc、ESLint、vite build 通过；541 页解析 55.45 s、峰值内存 253.5 MB、2,174 个 chunks | 单次运行、特定环境；长书解析用于稳定性案例，不外推为所有 PDF 的性能保证 |

程序化校验基准覆盖了 6 类硬错误（引用越界、编造数值、标错片段、无引用数值等）与 4 类正常/豁免情况（年份、页码、列表编号、数值等价写法、证据不足等）。测试还特意保留了两条盲区探针：一条“混合回答中一句带引用、另一句数值无引用”，一条“引用正确但语义结论超出原文”，提醒我们程序化校验不是完备的语义证明。语义核验模块用于补充带引用句子的支持性判断，但其并非独立 NLI，且生成模型与裁判同源，仍需在边界内使用。

这些结果验证了项目的几个关键选择：真实 cross-encoder 能改善检索排序；Guard Prompt 能提升语义支持率；Guard+verify 通过提高拒答率换取了更保守的接受；ReAct 的工具选择能力已经稳定，但最终合成仍受强校验约束。项目据此继续优化 Writer/Critic、引用编号对齐和数值豁免规则，而不是用“多调几次模型”掩盖评测问题。

### 3.3 可复现命令

```bat
cd backend
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe eval\run_eval.py
.venv\Scripts\python.exe eval\rerank_eval.py
.venv\Scripts\python.exe eval\critic_eval.py
.venv\Scripts\python.exe eval\agent_eval.py
.venv\Scripts\python.exe eval\agent_eval.py --live
.venv\Scripts\python.exe eval\answer_eval.py
```

其中 `rerank_eval.py`、`agent_eval.py --live` 和 `answer_eval.py` 需要 `DASHSCOPE_API_KEY`；离线部分可在无 Key 环境下复现。评测脚本、QA 集、校验基准、Agent 任务集和报告 JSON 均随仓库提供。

### 3.4 当前边界与后续计划

- 当前评测规模有限：检索 12 题、校验 46 条、Agent 12 任务、回答级 12 题×3 条件；回答级与 Agent live 均为单次采样。
- **未执行人工用户研究**：目前只有 `docs/USER_STUDY_PROTOCOL.md` 方案，没有“真实用户效率提升”的结论；不将 pilot 数据夸大为正式实验。
- 语义核验使用 LLM-as-judge，存在同源偏好；程序化校验存在未覆盖的语义编造场景；这些均已在 `docs/EVALUATION.md` 中列出。
- 下一步：扩大到 20 题×3 条件×3 次重复并增加人工金标；引入独立 NLI 补充语义核验；补充跨领域/中文论文评测、前端 E2E 和真实图谱渲染性能测试；按方案执行用户研究。

### 3.5 技术精编：测试、性能与部署

技术文档的测试体系包括 124 条 pytest、前端类型检查/ESLint/构建、离线评测与 CI。检索评测为 12 题 sparse-only 集；程序化校验为 46 条人工构造的实现一致性样例；回答级对照为 12 题×3 条件 pilot；Agent 默认 ReAct live 12 任务单次运行，工具召回/顺序 12/12、端到端 8/12（固定 Planner 历史 12/12 已单独归档）。这些结果的样本边界见 3.4。

性能与部署：541 页长书解析 55.45 s、峰值工作集 253.5 MB、2,174 chunks；100 节点合成图后端计算 152.89 ms；qwen3-rerank 平均每次约 0.475 s（含网络）。`start.py` 、Docker Compose、Nginx 与 GitHub Actions 覆盖本地/容器化/持续检查；`.env` 不入库。未覆盖：人工用户研究、跨领域/中文评测、前端 E2E、多文档并发、重复采样与置信区间。

**表 6-4　现场核验清单（`docs/VALIDATION.md`，含演示交付）**
| # | 核验点 | 核验方式 | 状态 |
|---:|---|---|---|
| 1 | 默认 ReAct 缺 live 评测 | `agent_eval.py --live`；看 `plan_source=react` | 已重跑：12/12 react、8/12 端到端；Planner 历史另存 |
| 2 | 包内无截图/视频 | 以 2.2 视频为准 | 包内无视频/截图；不提供示意图 |
| 3 | 无 vue-tsc/ESLint | `npm run typecheck` / `npm run lint` | 已接入并通过 |
| 4 | 联动滚动按比例 | 中英对照拖动任一栏 | 属实（`_syncCol`） |
| 5 | PDF 不可选中文本 | 原版 PDF 视图划选 | 属实（仅 canvas） |
| 6 | 541 页长书性能 | `python eval/bench_perf.py` | 已实测（55.45 s/253.5 MB） |
| 7 | 20+ 节点图谱 | `--graph-only` | 后端合成数据有；前端帧率缺 |
| 8 | 公式/表格/附录有限 | 看 `formula_objects`、OCR 空格、headings | 属实，已披露 |
| 9 | 反馈未接入排序 | `/search/feedback` | 属实（`score_for` 无调用方） |
| 10 | 单用户/内存向量库 | 查看全局 `CACHE/SESSIONS` 与 `vectorstore` | 属实 |
| 11 | 业务无鉴权 | 对比业务接口与 `/reviewer/*` | 属实（仅评审端点有令牌） |
| 12 | 演示交付口径 | 2.2 视频；未另附公网常驻地址 | 按此口径陈述 |


## 四、项目关键技术与功能界面

本节按功能组织关键技术，每个功能小节后附对应的实际运行截图。配图均来自本地实际运行界面（当前演示库为两版《Attention Is All You Need》（v7/v1）；BERT 等其他论文可继续上传），仅裁剪了浏览器地址栏，未做拼接或伪造。图 2 到图 10 分别紧随对应功能小节。

### 4.1 文献库：PDF 文档理解与版本管理

系统使用 PyMuPDF 抽取 PDF 文本、图片与版面信息，结合 PDF outline 和字号聚类生成标题树；对双栏排版做阅读顺序修正；对扫描件按页触发 RapidOCR；分别抽取公式、表格、图表、图注和参考文献，并按标题层级切分文本块。解析过程支持进度回调与后台异步执行，541 页长文档不会阻塞服务启动。

版本管理不只比较文件名：系统按内容识别重复论文，展示正文相似度、段落级增删改和参考文献变化，并支持保留当前版、覆盖或都保留。段落级对齐使用 difflib，离线可复现；在 v1/v7 案例中可见正文相似度约 0.49，参考文献 36→40（新增 6、删除 2）。

![文献库与自动入库](work_intro_images/01_library.jpg)
*图 2 文献库：论文总数/总页数、自动检索入库、去重提醒，以及 v7/v1 两版论文卡片。*

### 4.2 可信问答：混合检索与双层抗幻觉

检索侧使用 TF-IDF 稀疏召回和 DashScope Dense 向量召回，通过 RRF 合并排序；排序键与综合分数解耦，避免 RRF 的分数量级影响下游阈值。候选结果再交给真实的 qwen3-rerank cross-encoder 精排；无 Key 或失败时自动降级到关键词重排，不影响主链路。

检索结果以论文页码为追溯单位，支持页码级去重、页面级 Recall/MRR/nDCG 评测。该设计既保留了关键词检索在专有名词上的优势，也利用语义向量和 cross-encoder 改善同义表达与排序质量。

问答生成要求模型使用 `[n]` 标记引用。生成后依次经过：

1. **程序化校验**：引用编号范围、引用片段与原文锚点、数值是否出现在对应片段、引用覆盖情况；失败时给出原因。
2. **语义核验**：对带引用的句子判断“支持/无依据/矛盾”；严格模式下无依据或矛盾会拒答。
3. **Critic 与终态控制**：检查未标注事实断言、目标覆盖和回答完整性；不满足要求时触发拒答或 Writer 修订。

最终回答附上来源页码、片段、置信度与回答置信度，用户可点击原文溯源锚点核对。系统明确区分“候选/推断”和“得到证据支持的结论”，避免把候选论文当成已解决事实。

![抗幻觉问答](work_intro_images/02_qa.jpg)
*图 3 智能问答：提问 β1、β2 后返回 0.9/0.98，展示回答置信度、引用校验通过和原文溯源锚点。*

### 4.3 版式感知阅读与双语翻译

阅读模块提供原文、原版 PDF 和中英对照三种视图。原文视图按解析后的段落与标题层级渲染；中英对照按页翻译并联动滚动；原版 PDF 使用 PDF.js 连续滚动、按需渲染；标题树可跳转章节，正文引用编号与参考文献互跳，公式由本地 KaTeX 渲染。该模块的价值是：翻译、阅读与原始版式并存，证据定位不因翻译而丢失。

![中英对照阅读](work_intro_images/03_reading_bilingual.jpg)
*图 4 双语阅读：左侧原文、右侧译文，搭配标题树、联动滚动、引用编号和原版 PDF 切换。*

![原版 PDF 阅读](work_intro_images/04_reading_pdf.jpg)
*图 5 原版 PDF 阅读：PDF.js 保留论文原始版式，支持连续滚动与按需渲染。*

### 4.4 检索、追踪与开源校验

检索模块调用 arXiv API，支持按相关度或时间返回结果，并结合 GitHub REST API 校验代码仓库的存在性、star 与归档状态，给出“开源/未校验/归档”等标签和推荐理由；同时支持按论文名、arXiv 编号或参考文献列表自动入库。追踪模块持久化主题关键词，由后台线程定期刷新并写入收件箱。

![论文检索与追踪](work_intro_images/05_search.jpg)
*图 6 检索追踪：以 Transformer 为关键词返回 arXiv 结果，标注开源/代码校验状态并给出推荐理由。*

### 4.5 ReAct Agent 与多角色状态机

统一入口 Agent 使用 OpenAI 兼容的 Function Calling。默认路径为 ReAct 多轮循环：研究类请求首轮使用 `tool_choice=required` 强制至少调用一个工具；模型观察工具返回后继续调用或收敛。页面通过 SSE 展示计划、工具步骤、角色、token、替换和最终结果等事件。

工具层包含论文检索问答、图谱复核等能力，并暴露给 Planner/Critic 使用。无 API Key、工具异常或功能关闭时，系统回退到固定 Planner→Executor→Writer→Critic 状态机；Writer 根据 Critic 反馈修订。该设计既允许模型自主探索，也保留了可测试、可回退的确定路径。

### 4.6 引用图谱

图谱模块从正文引用抽取边，先做引用质量过滤（例如剔除仅在参考文献列表出现、正文没有实质引用的条目），再计算 PageRank 与中介中心性，区分基石论文、衍生论文和桥梁节点；同时加入版本关系边与证据文本。领域综述与前沿探索在结构化图数据基础上生成，前端以节点、边和说明面板呈现。

![引用图谱与领域综述](work_intro_images/06_graph.jpg)
*图 7 引用图谱：展示论文节点、关系边、基石/衍生论文与 PageRank，并生成领域简短综述和前沿探索。*

### 4.7 学术写作与可视化

写作 Copilot 分为论文框架、拓扑图脚本、CSV 可视化和学术翻译四个页签。论文框架只允许引用用户论文库中的真实文献，对未入库的经典方法明确说明“不引用”；CSV 可视化生成图表、Figure Caption 与 TikZ/pgfplots 代码；拓扑图支持 Mermaid、Graphviz、TikZ 和 Matplotlib；翻译页签提供中译英学术润色。前端公式由本地 KaTeX 渲染，图表由本地 ECharts 展示，减少对 CDN 的依赖。

![写作 Copilot 论文框架](work_intro_images/07_writing_framework.jpg)
*图 8 写作 Copilot 的论文框架页签：只使用用户文献库中的真实参考文献组织内容。*

![写作 Copilot 拓扑图脚本](work_intro_images/08_writing_topology.jpg)
*图 9 写作 Copilot 的拓扑图脚本页签：根据 RAG 流程生成 Mermaid 代码，可复制到论文或继续编辑。*

### 4.8 创新闭环

创新闭环从版本 diff 提取“论文发生了什么变化”，从结论中抽取 Future Work 原子 idea；旧 idea 校验结合后续论文时间线与相似度，区分“仍开放”和“可能已被解决”；“谁解决”返回 arXiv 候选论文。系统将所有判定标为候选/程序化证据，不把模型的主观判断包装成确定结论。

![创新闭环](work_intro_images/09_innovation.jpg)
*图 10 创新闭环：版本演进、Future Work 面板和图谱定位同屏展示；本页显示正文相似度约 0.49、5 条 Future Work 原子 idea，以及 2 个节点/1 条关系。*

### 4.9 全栈工程与可复现性

- 前端：Vue 3 + Vite + TypeScript，组件化实现统一入口与六大模块；支持 SSE 流式展示、PDF.js 原版阅读、本地 KaTeX/ECharts、主题与阅读弹层定位。
- 后端：FastAPI + Uvicorn；当前 OpenAPI 共 45 个路径、47 个操作，后端业务模块 21 个；模型调用、检索、解析、图谱、Agent 与评测解耦。
- 数据与配置：论文、解析 JSON、向量索引、缓存与追踪收件箱本地持久化；`.env` 与 `.env.example` 分离，`.env` 不入库。
- 运行与质量：`start.py` 一键启动并检查 8000/5173 端口；Docker Compose 容器化部署；GitHub Actions 执行 ruff、pytest、离线评测、前端类型检查、ESLint 与构建；124 条自动化测试与多份评测报告支撑复现。

### 4.10 技术精编：AI 技术方案

选型：qwen-plus 负责生成/规划，text-embedding-v3 提供 Dense 向量，qwen3-rerank 做真实 cross-encoder 精排；PyMuPDF + RapidOCR 负责解析/OCR；NetworkX 负责 PageRank/中介中心性；前端 PDF.js、ECharts、KaTeX 本地化。架构上选择单体分层、内存向量库与本地文件持久化，以适配单机评审。

**表 4-1　AI 技术选型对照**
| 能力 | 赛题推荐/候选 | 本系统选型 | 选择理由 | 代价 / 边界 |
|---|---|---|---|---|
| LLM | DeepSeek-V3/R1、GPT-4o/o3、Claude、Qwen2.5 | DashScope qwen-plus（可换模型） | 支持工具调用/JSON、中文稳定、与 Embedding 同平台 | 外网 + 付费 API；数据出本地 |
| Embedding | BGE-M3、bge-reranker-large、OpenAI Embedding-3 | text-embedding-v3（1024 维） | 同平台、双语语义检索 | Dense 失败整库降级为稀疏 |
| OCR / 解析 | PaddleOCR、MinerU、Marker、多模态大模型 | PyMuPDF + 自研版面 + RapidOCR | 本地 CPU、低部署成本、字体/坐标信息完整 | 公式非 LaTeX；复杂表格/扫描件空格受限 |
| 向量检索 | Milvus / Qdrant / Chroma / FAISS | 自研内存 VectorStore（TF-IDF + Dense + RRF） | 单机零依赖、每篇 `.npy` 复用 | 无 ANN、单进程内存、规模受限 |
| 重排 | BGE reranker / cross-encoder | qwen3-rerank（DashScope）+ 关键词兜底 | 真实 cross-encoder；失败可降级 | 额外 API 延迟/费用；评测仅 12 题 |
| 图算法 | NetworkX / igraph | NetworkX | 成熟、易解释、CPU 足够 | 标题词匹配的引用边有漏连 |
| Agent 编排 | LangChain / LlamaIndex / LangGraph | 自建 ReAct + 多角色状态机 | 可控、可测试、SSE 事件与降级清晰 | 自有抽象需维护；非多模型协同 |
| 前端框架 | React+Next.js、Vue3+Nuxt3 | Vue 3 + Vite（SPA） | 组件化、开发成本低、部署简单 | 无 SSR；已有 vue-tsc/ESLint，但无前端单测 |
| 渲染/可视化 | PDF.js、ECharts/AntV G6/Cytoscape、KaTeX、Mermaid | PDF.js、本地 ECharts、本地 KaTeX | PDF 原版还原、图谱/公式离线可用 | PDF 无文本层 |
| 持久化 | 向量库 + 关系/文档数据库 | 本地 JSON / NPY / JSONL | 免运维、证据可直接核对 | 单机、无事务、并发受限 |

Agent 使用 9 个 Function Calling 工具（表 4-2），由 `main._run_tool` 统一执行；研究类请求首轮 `tool_choice=required`，模型返回 `tool_calls` 后执行并回填工具消息，最多 6 轮；无 `tool_calls` 且有 `content` 时进入 Writer/Critic；异常回退固定状态机，最多修订 1 次（图 12、图 13）。

**表 4-2　Function Calling 工具清单（9 个）**
| 工具 | 作用 | 主要参数 | 实际落点（`main._run_tool`） |
|---|---|---|---|
| `rag_qa` | 单篇/多篇 RAG 问答（带页码溯源与置信度） | `query`、`paper_ids`、`top_k` | 调用 `qa(QABody(...))` |
| `dedup` | 检测重复/相似版本并给出建议 | `query` | `_find_duplicates()`（标题相同或内容分≥0.9） |
| `read_translate` | 列出入库论文供阅读翻译 | `query` | 返回可读论文清单（薄封装） |
| `arxiv_search` | arXiv 检索 + 本地相关性 + GitHub 校验 | `query`、`max_results` | `search_arxiv(...)` |
| `graph_review` | 引用图谱、基石/衍生、综述与未来方向 | `query` | `get_graph()`（返回图谱数据；综述由独立接口生成） |
| `writing_copilot` | 论文框架/拓扑脚本/CSV 可视化/翻译 | `query` | 命中“框架/idea/Abstract…”时调用 `llm.writing_framework`，否则返回能力说明 |
| `ingest_papers` | 按论文名/编号/参考文献自动下载入库 | `query`、`references`、`max_results` | `_ingest_impl(...)`，单次上限 5 篇 |
| `validate_ideas` | 校验 Future Work 是否已被后续论文解决 | `query`、`scope` | `idea_validation_endpoint(...)` |
| `general` | 无法归类时一般性回答 | `query` | 返回“已收到…”说明 |

![ReAct 多轮 Function Calling 时序](work_intro_images/11_tech_react.png)
*图 12 ReAct 多轮 Function Calling 时序（技术文档图 4-1）。*

![固定降级状态机](work_intro_images/12_tech_fallback.png)
*图 13 固定降级状态机（技术文档图 4-2）。*

抗幻觉采用“程序校验 + 语义核验 + Critic”三层：程序层检查引用范围、数值出处、标错片段等；语义层把带 `[n]` 的句子判为 supported/unsupported/contradicted；严格模式下不通过即拒答（表 4-3）。

**表 4-3　程序化抗幻觉规则**
| 规则 | 代码位置 | 触发与处置 | 盲区 |
|---|---|---|---|
| 引用编号越界 | `verify.py::verify_answer`（引用白名单） | cites ⊄ [1..N] → fail，替换拒答 | 只检查编号范围，不检查语义是否支持 |
| 数值无出处 | `verify.py::_num_set` / 逐句回查 | 数值不在所引（或全部）片段 → fail，拒答 | 数字存在但语义错用仍可通过 |
| 数值标错片段 | 同上 | 只在其他片段出现 → warn，不拒答 | 依赖片段数值集合，集合大时区分度低 |
| 未标引用数值 | `verify.py`：无 `[n]` 且含数值 | fail，拒答 | 只在整段完全无引用时触发 |
| 标识符/日期/编号列表 | `verify.py::_clean`（ARXIV/DATE/URL/ENUM） | 不作为量化断言回查 | 可能豁免掉同名数字（如真实计数恰似编号） |
| 语义不支持/矛盾 | `semantic_verify.verify_semantic` | contradicted 必 fail；unsupported 在严格模式 fail/否则 warn | LLM 裁判非独立 NLI；只核验带引用句子 |
| 未标注事实断言 | `critic.py::_uncited_claims` | 带断言动词且无 `[n]` → warn | 依赖英文动词表，中文断言漏检 |
| 目标未覆盖 | `critic.py::_goal_addressed` | 回答不含规划关键词 → warn | 关键词短/同义改写时误报 |
| 修订 | `agent.py::_write_and_critique` | fail 且 revision<1 → 重写，否则拒答 | 最多修订 1 次，不保证语义正确 |

![RAG 混合检索与抗幻觉校验链路](work_intro_images/13_tech_rag.png)
*图 14 RAG 混合检索与抗幻觉校验链路（技术文档图 4-3）。*

检索侧采用中英混合分词与同义词改写，RRF K=60，保留稀疏与 Dense 的 0–1 混合分用于阈值；Dense 失败降级稀疏，qwen3-rerank 失败降级关键词；多篇范围按当前 hits 重编号引用。Prompt 侧采用角色拆分、JSON/纯文本/脚本格式约束、按任务温度；历史取最近 8 条、工具观察截断并启用 LLM 缓存；未做显式 token 预算/GPU 推理。


### 4.11 技术精编：实现映射与创新

技术文档把六个模块映射到实现文件/接口、官方测试用例与可验证证据（表 5-1）。技术创新包括双层抗幻觉、RRF 排序键与阈值分数解耦、PDF outline 优先标题树、双栏阅读顺序、版本段落级对齐、ReAct + 多角色状态机、真实 cross-encoder 与语义核验；应用创新是证据约束型科研助手、演示即验证、可复现评测与双通道交付。

**表 5-1　六大模块 ↔ 实现文件/接口 ↔ 官方测试用例 ↔ 可验证证据**
| 模块 | 实现文件 / 接口 | 官方测试用例 | 可验证证据 |
|---|---|---|---|
| M1 解析与去重 | `pdf_parser.py`、`pdf_layout.py`、`main.py`（`/upload`、`/papers/{id}/parse`、`/version`） | v7 & v1 去重/版本；v1 矢量解析；v1_img 扫描件；541 页长书 | `baseline/{baseline_parse,inspect_parse,ocr_check,probe_diff}.json`；`tests/test_parse_quality.py`；`bench_perf_report.json` |
| M2 抗幻觉问答 | `vectorstore.py`、`rerank.py`、`verify.py`、`semantic_verify.py`、`critic.py`、`main.py`（`/qa`、`/qa/stream`） | v7/v1 问答（超参/GPU/BLEU/引用信息）；多文对比（自定义论文） | `eval/*_report.json`、`eval/qa_set.json`、`eval/critic_cases.json`；`tests/test_verify.py`、`test_semantic_verify.py`、`test_critic.py`、`test_retrieval_rrf.py` |
| M3 阅读与翻译 | `ReadView.vue`、`PdfReader.vue`、`main.py`（`/read`、`/cite/{n}`、`/translate`） | v1 单双栏、公式/表格；引用跳转（数字型） | `baseline/inspect_parse.json`；`tests/test_ingest_and_cite.py`；`frontend/e2e/smoke.spec.js`（未接入 CI） |
| M4 检索追踪推荐 | `arxiv_engine.py`、`github_engine.py`、`tracker.py`、`main.py`（`/search/arxiv`、`/ingest/arxiv`、`/tracking/*`） | 非官方 PDF 用例；外部 API 行为 | `tests/test_github_engine.py`、`test_tracker.py`、`test_ingest_and_cite.py`；`docs/EVIDENCE_INDEX.md` |
| M5 图谱与综述 | `graph_engine.py`、`future_work.py`、`idea_validation.py`、`GraphView.vue`、`InsightView.vue` | v1/v7 版本边与参考文献演进；Future Work 抽取 | `baseline/probe_diff.json`、`future_work.json`；`tests/test_graph*.py`、`test_idea_validation.py`；`bench_perf_report.json`（合成图） |
| M6 写作与可视化 | `viz_engine.py`、`llm.py`、`main.py`（`/writing/*`、`/viz/csv`）、`WriteView.vue` | CSV → TikZ/Mermaid 等 | `tests/test_viz_tikz.py`；`viz_engine.py`；无独立评测（已知缺口） |


## 五、发表、获奖及项目基础说明

- **发表情况**：截止本次作品提交，本项目尚未以论文、专利、软件著作权等正式成果发表，也未公开发布正式论文。
- **获奖情况**：本项目此前未参加其他竞赛，未获得任何奖项；本次为首次以该作品参赛。
- **项目基础**：本项目为自主设计与开发，未基于其他竞赛作品或现有商业管理系统二次封装。系统使用公开可获取的开源框架与组件（Vue、Vite、FastAPI、PyMuPDF、RapidOCR、PDF.js、ECharts、KaTeX、NetworkX、NumPy、pandas、matplotlib 等）以及阿里云百炼模型服务、arXiv 与 GitHub 公共接口；相关依赖遵循各自的开源许可证。
- **数据与代码**：本项目仓库用于可复现交付，论文数据来自公开 arXiv 论文及赛题提供的 PDF；真实 API Key 不进入仓库和提交包。

## 六、结语

科研助手 Agent 应用系统并不是把大模型接口套上一个聊天框，而是围绕“证据可追溯、结论可复核、过程可复现”重新组织论文阅读、检索、图谱、创新发现和写作。它把研究者的工作流拆成可验证的步骤，并用自动化测试、离线评测、运行时校验和 Agent 工具编排逐步约束模型输出。

当前版本已经完成从论文入库到问答、阅读、追踪、图谱、创新闭环和写作的完整闭环，并在 124 条测试与多组评测上建立了可复现证据；也明确记录了小样本、用户研究未执行、语义核验依赖 LLM 裁判等边界。后续将继续扩大评测规模、执行用户研究并改进文档结构解析与 Agent 最终合成，使系统从一个可演示原型走向更稳定、更可信的科研工具。

### 6.1 技术精编：已知局限与后续路线

技术文档列出 21 项局限，主要包括：语义核验为 LLM 裁判而非独立 NLI，且只核验带引用句子；程序化校验对混合回答/语义越界有盲区；cross-encoder 只有单篇 v7 12 题验证；公式/复杂表格/扫描空格和附录结构有限；PDF 无文本层、翻译仅划词/当页；单机单用户、业务路由无鉴权、反馈未接入排序；默认 ReAct 端到端 8/12；用户研究未执行。

后续路线：P0 将默认 ReAct 的失败样本作为回归并统一视频/README 口径；P1 扩大回答级对照并做人工评阅、5–10 人用户研究、段落级锚点、公式/文本层、前端性能与并发；P2 独立 NLI/外部向量库、多用户/鉴权、本地开源模型与跨学科评测。

