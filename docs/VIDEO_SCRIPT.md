# 演示视频分镜脚本（VIDEO_SCRIPT）

> 总时长 6–7 分钟，1080p，普通话讲解，可配字幕。所有数字与 `docs/TECHNICAL.md`、`backend/eval/eval_report.json` 一致。

| 时间码 | 画面 | 口播要点 | 对应维度 |
|---|---|---|---|
| 0:00–0:30 | 首页 + 一句话定位 | 科研工作三件重复劳动（读/问/判）；本作品是「证据约束型科研助手」，每个结论都能落到论文页码并程序复核 | 学术价值 |
| 0:30–1:20 | 上传 v7 → 解析进度 → 细粒度解析页 | 标题树（outline，22 条真实层级）、作者 8 人、摘要、图注 Figure 1–5、表格 | Agent 解析 7% |
| 1:20–2:00 | 智能问答：问 β1/β2、GPU、BLEU | 流式回答 + 来源页码锚点 + 置信度；展示 verify（程序）+ 语义核验（LLM 裁判）通过；失败时展示拒答 | RAG 8% + 抗幻觉 |
| 2:00–2:40 | 上传 v1 → 版本 diff 页 | BLEU 41.0→41.8、参考文献 36→40（新增 6 删除 2）、keep/overwrite 策略 | 创新 8% |
| 2:40–3:30 | Future Work 页 | 从 Conclusion 抽出 2 条 idea（扩展到其他模态 / 受限注意力），可追溯来源段落 | 创新 10% |
| 3:30–4:20 | 引用图谱 | 版本边（v1↔v7）+ 节点元数据 + 边 evidence + PageRank 基石 | 创新 10% |
| 4:20–5:00 | Agent 对话：输入「对比 BERT 与 Transformer」 | 默认 ReAct（首轮强制至少调一个工具）；展示 plan_source=react 与多轮 step/工具结果；固定 Planner 为异常回退；默认 ReAct live 8/12、工具召回/顺序 12/12 | Agent 编排 9% |
| 5:00–5:30 | 抗幻觉演示 | 问一个论文里不存在的数值或语义越界断言 → 程序/语义核验判 fail → 拒答并给原因；再问存在的数值 → 正常回答 | 抗幻觉 8% |
| 5:30–6:00 | 检索/Agent 评测 + Docker | recall@5=1.0；离线关键词 MRR 0.7736→0.8819，qwen3-rerank 再提升到 0.9167 / nDCG@5 0.8485；46 条校验基准；ReAct live 8/12；回答级 pilot（Guard+verify 拒答 5/12）；docker compose up + CI 124 测试 | 工程 10% |
| 6:00–6:40 | 复现方式与交付索引 | README / Docker 一键复现步骤、评审只读核对端点、技术文档与评测报告索引 | 价值/实用 |
| 6:40–7:00 | 局限与展望 | 语义核验为 LLM 裁判而非独立 NLI；回答级对照仅 12 题单次 pilot；用户研究仅方案；公式/三线表、前端帧率/并发、无公网常驻演示 | 学术价值 |

## 录制检查表

- [ ] 分辨率 1080p、静音系统通知、关闭无关弹窗
- [ ] 提前预热后端（首次 LLM 调用较慢）
- [ ] 全程使用本地可复现环境录制，不依赖外部网络
- [ ] 所有出现的数字能当场在 `eval/eval_report.json`、`eval/rerank_eval_report.json`、`eval/critic_eval_report.json`、`eval/agent_eval_report_live.json`、`eval/answer_eval_report.json`、`docs/EVALUATION.md`、`docs/TECHNICAL.md` 找到出处
- [ ] 口播每段不超过 2 句，屏幕操作与口播同步

## 3 个 30 秒「惊艳点」（可单独截取）

1. **版本演进**：v7→v1 上传 → diff 弹出 BLEU 41.0→41.8 与参考文献增删。
2. **Future Work**：Conclusion 抽出 2 条 idea，点开看到来源段落。
3. **抗幻觉拒答**：编造数值 → Critic fail → 拒答 + 原因。
