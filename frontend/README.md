# 前端模块（Vue 3 + Vite + TypeScript）

科研助手 Agent 系统的前端界面，按功能拆分为多个组件，共享状态在 `src/store.ts`。

## 目录

- `src/App.vue`：外壳（侧栏导航 + 当前模块路由 + 桌宠）
- `src/components/HomeView.vue`：统一入口 + Agent 对话（Function Calling / ReAct 流式）
- `src/components/LibraryView.vue`：文献库（上传 / 解析 / 去重 / 自动入库）
- `src/components/QaView.vue`：抗幻觉 RAG 问答
- `src/components/ReadView.vue`：双语阅读（连续滚动、双向引用跳转、KaTeX 公式、表格）
- `src/components/PdfReader.vue`：PDF.js 原版渲染
- `src/components/SearchView.vue`：arXiv 检索、GitHub 校验、领域追踪
- `src/components/GraphView.vue`：引用图谱、基石论文、综述
- `src/components/InsightView.vue`：版本演进、Future Work、旧 idea 程序化校验
- `src/components/WriteView.vue`：写作与数据可视化 Copilot
- `src/components/PetWidget.vue`：桌宠问答
- `src/api.ts` / `src/markdown.ts` / `src/store.ts` / `src/theme.css`：接口、渲染、状态与主题

## 启动

```bash
npm install
npm run dev      # http://localhost:5173（/api 代理到后端 8000）
npm run build    # 产物在 dist/
```
