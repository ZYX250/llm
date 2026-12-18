# 创新点说明（INNOVATION）

> 一句话主张：**把「抗幻觉」从提示词约束升级为程序判定，并把论文版本、未来方向、图谱、追踪串成一条可复现的科研闭环。**

## 1 创新故事线（四环节闭环）

论文会演进 → 论文自己提出未来方向 → 这些方向后来被谁解决、哪些仍开放 → 放进 20 篇论文图谱里定位并持续追踪入库。

```
v1/v7 版本 diff ──► Future Work 原子 idea 抽取 ──► 谁解决/仍开放 ──► 图谱定位 + arXiv 追踪 + 点赞入库
```

## 2 与「普通论文 RAG 助手」的差异

| 对比项 | 普通 RAG 助手 | 本作品 |
|---|---|---|
| 抗幻觉 | System Prompt「不要编造」 | 程序化 Critic：引用白名单 + 数值回查 + 未标注断言 + 目标覆盖，fail 即拒答 |
| 标题树 | 字号启发式，正文行被误判 | PDF outline 优先，158→22 条真实层级 |
| 作者 | 只认 "Author:" 前缀，常为空 | 版面抽取 8/8 全对（姓名/机构/邮箱/顺序） |
| 版本 | 只看文件名 | 段落级 diff（BLEU 41.0→41.8、参考文献 36→40）+ keep/overwrite 策略 |
| Future Work | 让模型「写」未来方向 | 从 Conclusion 抽取原子 idea，每条可追溯 |
| 检索 | 单一向量 | TF-IDF+Dense+RRF → rerank，recall@5=1.0、nDCG@5=0.83 |
| Agent | 单轮问答 | Planner→Executor→Critic 三段可观测轨迹 |
| 部署 | 本地脚本 | Docker compose 一键 + CI + 83 条测试 |

## 3 技术创新点（每个都有代码位置 + 演示步骤）

1. **程序化抗幻觉 Critic**（`backend/critic.py`）：引用白名单 + 数值逐句回查 + 未标注事实断言 + 目标覆盖。演示：问一个论文里不存在的数值 → Critic 判 fail → 拒答并给出原因。
2. **RRF 排序键与分数解耦**（`backend/vectorstore.py`）：排序用 RRF 名次、阈值判断保留 0~1 混合分，避免 RRF 分数量级击穿下游阈值。
3. **PDF 书签优先的标题树**（`backend/pdf_parser.py`）：outline → 层级 + 编号 + parent，字号聚类兜底；把 158–170 条伪标题压到 22 条真实层级。
4. **双栏阅读顺序 A3 修正版**（`backend/pdf_layout.py`）：span 级 gutter 检测 + 逐行成对校验 + 全宽块切 band；单栏不误判（v1/v7 15/15 单栏）。
5. **版本段落级对齐**（`backend/diff_engine.py`）：摘要/正文/参考文献三层 difflib 对齐，离线可复现，threshold 可配置。

## 4 应用创新点

- **证据约束型科研助手**：每个结论落到「论文 + 页码」，点开可复核；复核不过就不出答案。
- **演示即验证**：v1/v7 diff、Future Work 抽取、编造数值拒答，三条路径现场可复现。
- **离线可复现评测**：83 条 pytest + 检索 recall/nDCG 评测 + Agent 任务成功率（离线规划 12/12），不依赖 API key。
- **双通道交付**：本地一键 + Docker compose + CI；评审只读 token。

## 5 局限性与适用边界

- 公式未做 LaTeX 结构化还原；表格三线表还原待加强。
- 「谁解决」追踪依赖 arXiv/embedding，需网络补齐。
- 单机内存向量库，20 篇规模内流畅，更大规模需外部向量库。
