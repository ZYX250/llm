# 科研助手 Agent 应用系统 · 技术文档

**参赛作品**：科研助手 Agent 应用系统

**参赛者**：赵羽翔

**单位**：马鞍山学院 · 大数据与人工智能学院

**技术栈**：Vue3 + FastAPI + 通义千问（qwen-plus / text-embedding-v3）

**代码仓库**：github.com/ZYX250/llm

**版本**：v3（2026-12-18；多角色 Agent 状态机 + 线上评测版）

---

## 1 项目概述

### 1.1 问题：科研工作被三件重复劳动拖住

科研人员的时间大量消耗在文献处理上，而这三件事在现有工具链里是断开的：

- **读**：一篇 PDF 要先摸清章节结构、再逐页翻译，双语对照靠人工复制。
- **问**：想确认某个具体数值或结论，得翻回原文逐页比对；通用对话模型会编造页码。
- **判**：判断一个领域哪些工作是奠基性的，只能靠阅读量堆积，工具给不出引用关系。

更关键的是信任问题：大模型在科研场景里最常见的失败不是答不出，而是**答得像真的**——给出一个并不存在于论文中的数值，还配上很正规的引用编号。如果系统不能证明「这句话出自第几页」，它在科研场景里就没有使用价值。

### 1.2 定位：证据约束型科研助手

本项目把这条链路做成闭环：**论文进来 → 被结构化 → 可被检索 → 回答必须给出出处 → 出处可被程序复核 → 复核不过就不给答案。**

三条贯穿全系统的设计原则：

| 原则 | 含义 | 落点 |
|---|---|---|
| 内容必须可结构化 | PDF 是标题树/表格/公式/参考文献的集合，不是一段文本 | `pdf_parser.py` 输出 `paper.json` |
| 回答必须可溯源 | 每个结论落到「论文 + 页码」，用 [n] 编号回指 | `verify.build_context()` + GUARD_PROMPT |
| 溯源必须可复核 | 不靠「请勿编造」，程序逐句比对数值出处 | `verify.py` + `critic.py` |

### 1.3 工程概况

| 指标 | 数值 |
|---|---|
| 后端模块 | 16 个（main + parser / layout / vectorstore / rerank / planner / critic / agent / verify / diff / future_work / graph / feedback / arxiv / viz / llm） |
| 测试 | 113 条 pytest，全部离线可复现 |
| 端点 | 38 个 |
| 评测 | 检索消融 + 46 条校验基准 + Agent 线上 12/12（平均 1.75 步） |
| 部署 | Docker compose 一键 + CI（ruff + pytest + 离线评测 + build） |

---

## 2 需求分析

| 角色 | 核心痛点 | 本系统解法 |
|---|---|---|
| 研究生（读） | 英文读得慢、引用理不清 | 原版 PDF 渲染 + 引用跳转 + 划词翻译 + 中英联动滚动 |
| 研究生（写） | 框架/图表/综述难写 | 论文框架 + CSV 图表 + Caption + 综述 + Future Work |
| 科研新手 | 不知道经典与前沿 | 版本 diff + Future Work 追踪 + 图谱基石定位 + arXiv 追踪 |

非功能需求：长文档不阻塞（后台线程解析）、重启不丢文献库（paper.json 落盘）、密钥不入库（.env + .gitignore + .dockerignore）、可扩展（工具注册表 + 模块化）。

---

## 3 系统架构设计

```
前端 Vue3（阅读/问答/检索/图谱/写作/Agent）
        │ /api（vite 代理 / nginx 反代）
FastAPI 后端
  ├─ pdf_parser（多模态解析） ── pdf_layout（双栏阅读顺序）
  ├─ vectorstore（TF-IDF+Dense+RRF） ── rerank（重排）
  ├─ planner → agent(多角色状态机) → critic（编排 + 校验）
  ├─ diff_engine / future_work / graph_engine / feedback
  └─ llm（统一封装） / arxiv_engine / viz_engine / verify
外部：DashScope API、arXiv API、本地 papers/ 目录（paper.json + vectors.npy）
```

关键数据流（上传→可信回答）：`/upload` → 后台线程 `parse_pdf` → `paper.json` + 向量落盘 → `/qa` 检索（scope 限定）→ `build_context` 编号 → 受约束生成 → `verify` + `critic` 复核 → pass/warn/fail。

---

## 4 AI 技术方案

### 4.1 大模型选型理由

| 维度 | 结论 |
|---|---|
| 中文能力 | qwen-plus 中文表达优于同价位英文原生模型 |
| 网络可达 | DashScope 境内接入，避免海外冷连接超时 |
| 工具调用 | qwen-plus 原生 Function Calling，编排无需微调 |
| 向量质量 | text-embedding-v3 1024 维，与对话模型同一 Key |
| 可替换 | OpenAI 兼容协议，模型名由环境变量控制 |

### 4.2 抗幻觉：从提示词约束升级为程序判定

`critic.py` 四重校验（引用白名单 / 数值逐句回查 / 未标注事实断言 / 目标覆盖），fail 即拒答。流式场景用 `replace` 事件撤回已上屏内容。演示：问一个论文里不存在的数值 → fail 拒答并给出原因。评测：`critic_cases.json` 46 条合成样例 + 2 条盲区探针；verify/Critic 状态一致率均 1.0、fail/warn F1 均 1.0；语义蕴含与混合回答未引用数值两类盲区见 `EVALUATION.md`。

### 4.3 检索：双路混合 + RRF + 重排

TF-IDF（0.4）+ Dense（0.6）→ RRF 定序（排序键与分数解耦，避免 RRF 分数量级击穿阈值）→ `rerank.py` 重排（离线关键词兜底，预留 cross-encoder）。离线 v7 12 题消融：无重排 MRR 0.7736 / nDCG@5 0.7873 → 关键词重排 0.8819 / 0.8275；dense 缺失时降级为 sparse，cross-encoder 仍为后续。

### 4.4 Agent：多角色状态机（Planner → Executor → Writer → Critic）

`planner.py` 的 PlannerAgent 产出带参计划 → `agent.py` 的 ExecutorAgent 按顺序执行工具并写入共享黑板 → WriterAgent 基于带编号观察撰写（`stream=True` 时 token 级流式）→ CriticAgent 校验最终回答并在 fail 时触发 Writer 修订（最多一次，仍 fail 拒答）。SSE 事件为 `state/step/token/replace/final`；2026-12-18 线上 12 任务实测 12/12、平均初始计划 1.75 步（Critic 9 pass/3 warn/0 fail），证据 `eval/agent_eval_report_live.json`。相关工作与定位见 `docs/RELATED_WORK.md`。

---

## 5 核心功能实现

### 5.1 模块一：PDF 管理与细粒度解析

标题树（outline 优先，158→22 条真实层级）、作者（8/8 全对）、摘要（去脚注）、表格（过滤 39–56 列假表）、图注（Figure 1–5）、参考文献、阅读顺序（单栏不误判双栏）。

### 5.2 模块二：抗幻觉知识问答

查询改写 → 双路检索 → 上下文编号 → 受约束生成 → verify+critic 复核 → 分级输出（高/中/低置信度）+ 来源锚点 + Critic 展示。

### 5.3 模块三：版式感知阅读与翻译

原版 PDF 渲染（iframe/PDF.js）、引用 [n] 跳转、划词翻译、中英双栏联动滚动、字号/跳页、真实标题树目录（无标题树时回退每页概览）。

### 5.4 模块四：论文检索、追踪与推荐

arXiv 检索 + GitHub 可复现标记 + 点赞/踩（feedback.jsonl 持久化）+ 版本保留/覆盖策略。

### 5.5 模块五：引用图谱与综述

引用边/版本边（带 evidence）+ PageRank 基石 + 衍生论文 + Future Work 抽取（原子 idea）。

### 5.6 模块六：学术写作与可视化

论文框架（真实参考文献）、TikZ/Mermaid/Graphviz 脚本、CSV 图表 + Caption、学术翻译。

---

## 6 测试与部署

### 6.1 测试

113 条 pytest（原 83 条 + ReAct / GitHub 校验 / arXiv 追踪 / 旧 idea 校验 / 引用含金量 / 自动入库与正文引用定位 21 条 + CSV→TikZ 6 条 + arXiv 查询构造 3 条）。检索评测 recall@5=1.0、MRR=0.8819、nDCG@5=0.8275；校验基准 46 条；Agent 固定规划路径历史线上 12/12（平均 1.75 步）与离线 12/12（1.17 步），当前默认 ReAct 路径需联网重跑 `--live`；协议与局限见 `docs/EVALUATION.md`，相关工作见 `docs/RELATED_WORK.md`。

### 6.2 部署

Docker compose（backend + frontend/nginx，SSE 关缓冲，数据卷持久化）；CI（ruff + pytest + 前端 build）；本地 `python start.py` 一键启动。

### 6.3 安全与合规

密钥走环境变量，不入库/镜像/日志；评审只读 token（REVIEWER_TOKEN）；CORS 白名单。

---

## 7 创新点说明

### 7.1 技术创新点

1. **程序化抗幻觉 Critic**（`critic.py`）：把判断权交给正则与集合比对，模型说了不算。
2. **RRF 排序键与分数解耦**（`vectorstore.py`）：避免 RRF 分数量级击穿下游阈值。
3. **PDF 书签优先标题树**（`pdf_parser.py`）：158–170 条伪标题 → 22 条真实层级。
4. **双栏阅读顺序 A3 修正版**（`pdf_layout.py`）：span 级 gutter 检测 + 逐行成对校验，单栏不误判。
5. **版本段落级对齐**（`diff_engine.py`）：摘要/正文/参考文献三层 difflib 对齐，离线可复现。

### 7.2 应用创新点

证据约束闭环、演示即验证（v1/v7 diff / Future Work / 编造数值拒答）、可复现评测（113 测试 + recall/nDCG + 46 条校验基准 + Agent 线上 12/12/平均 1.75 步）、双通道交付（本地 + Docker + CI）。

---

## 8 总结与展望

### 8.1 总结

系统以「证据约束」为主线，把科研文献处理做成闭环：论文被结构化，回答落到具体页码，落到页码的结论再经过程序复核。

### 8.2 已知局限

- 公式为「行级文本识别 + 页码定位」，未做 LaTeX 结构化还原（需 MinerU/pix2tex）。
- 表格用 find_tables，复杂三线表列数偏少。
- PDF.js 原版渲染与 KaTeX（CDN）已集成；PDF 画布层文本选择、公式可选中为后续增强。
- 程序化校验只覆盖引用/数值一致性，不做语义蕴含；46 条基准中混合回答未引用数值、语义越界两类盲区会漏检。
- 「谁解决/仍开放」自动判定未完成（已有 arXiv 候选检索）；反馈落盘但未接入排序；一键入库未实现；单机内存向量库、单用户会话。
- 评测规模有限：检索为单篇 12 题 sparse-only；Agent 线上为单次 12 任务，只衡量工具/顺序/Critic/非空，无重复采样与答案正确性人工判定；用户研究尚未做。

### 8.3 未来展望

接入 cross-encoder 精排、结构化公式识别与三线表还原、Semantic Scholar/OpenAlex 学术图谱、多用户与任务队列；评测方面补充重复线上 Agent 采样与答案正确性判定、普通 RAG / Guard / Guard+verify 的回答级对照、语义蕴含校验与用户研究。

---

## 附录：接口清单（新增/变更）

`GET /papers/{id}/file`、`/diff/{other}`、`/future-work`、`GET /agent/plan?q=`、`POST/GET /search/feedback`、`POST /papers/{id}/version`；`/qa`、`/qa/stream` 新增 `critic` 字段；`/graph` 节点带元数据、边带 evidence。
