# 前端集成与构建指南（FRONTEND_INTEGRATION）

> 前端已组件化：`frontend/src/App.vue` 仅保留外壳，各模块在 `frontend/src/components/*.vue`（脚本使用 TypeScript，`api.ts` / `store.ts` / `markdown.ts` 为共享 TS 模块，`theme.css` 为全局主题）。
> PDF.js 原版渲染（连续滚动懒加载）与 KaTeX 已集成（见 §3）；`npm run build` 已在本机通过（41 modules，含 pdf.worker 资产）。

## 1 本机构建验证（必做）

```cmd
cd frontend
npm install
npm run build          # 若报错，把报错贴回给我
npm run dev            # 本地预览 http://localhost:5173
```

后端照旧：`cd backend && .venv\Scripts\python.exe -m uvicorn main:app --port 8000`（或根目录 `python start.py`）。

## 2 已合入的阅读交互（无需额外依赖）

- **原版PDF**：阅读页「原版PDF」按钮 → `<PdfReader :src="/api/papers/{id}/file" :continuous="continuous" />`（PDF.js 画布渲染，支持翻页/缩放/自适应；连续滚动模式按需懒加载页面，后端 `GET /papers/{id}/file`）。
- **双向引用跳转**：正文 `[n]` 可点击 → 参考文献浮层并在侧栏参考文献列表定位；点击参考文献条目 → 调 `/papers/{id}/cite/{n}` 找到正文出现页 → 跳页并高亮 `[n]`。
- **划词翻译**：选中文字 → 浮层「翻译选中文字」→ `/translate`。
- **中英对照联动滚动**：双栏按比例同步，附开关。
- **QA Critic**：`/qa` 回答下方展示 Critic 校验（fail/warn 列出 issue）。
- **版本对比 / 未来方向**：首页快捷操作，分别调 `/papers/{a}/diff/{b}` 与 `/papers/{id}/future-work`。

## 3 已集成：PDF.js 原版渲染 + KaTeX 公式

### 3.1 安装
`frontend/package.json` 已声明 `pdfjs-dist@4.10.38`，执行：
```cmd
cd frontend
npm install
```

### 3.2 PDF.js（原版PDF 渲染）
- 已接入阅读页「原版PDF」：`<PdfReader :src="'/api/papers/'+readPaper+'/file'" />`。
- 组件 `frontend/src/components/PdfReader.vue` 支持翻页、缩放、按容器宽度自适应、连续滚动 + IntersectionObserver 按需渲染（541 页长文档不一次性建画布），加载失败有重试。
- worker 导入为 `pdfjs-dist/build/pdf.worker.min.mjs?url`（v4 命名；升级到 v5+ 改成 `pdf.worker.mjs`）。
- 文字选中/引用跳转/划词翻译仍在「原文/中英对照」文字模式（PDF.js 画布层不做文本选择）。

### 3.3 KaTeX（公式渲染）
- 公式由 `index.html` 引入的本地 KaTeX 0.16.9（`public/katex/`，含字体，无 CDN）渲染；`src/markdown.ts` 的 `renderRich()` / `renderFormula()` 处理 `\[...\]` / `\(...\)` / `$$...$$` / `$...$`，问答、解析公式页签与阅读正文的公式条自动生效；阅读页还会按页展示 HTML 表格与连续滚动页面。
- 未引入 `katex` npm 包；若需完全离线，把 `katex.min.js`、`katex.min.css` 与字体文件放进 `frontend/public/katex/`，改 `index.html` 的引用即可。

## 5 端到端冒烟测试（可选）

```cmd
cd frontend
npm install -D @playwright/test
npx playwright install chromium
npx playwright test          # 后端需已启动在 8000，且已上传 v1/v7
```

测试见 `frontend/e2e/smoke.spec.js`，覆盖：首页模块导航 / 问答来源锚点与 Critic / 阅读页原版PDF与中英对照 / 首页版本对比与未来方向入口 / `/agent/plan` 接口。

## 6 验收清单（build 后逐项点）

- [ ] `npm run build` 无报错
- [ ] 阅读页「原版PDF」能显示论文原貌、翻页与缩放（PDF.js）
- [ ] 正文 `[n]` 点击弹出参考文献
- [ ] 选中文字 → 划词翻译出译文
- [ ] 中英对照滚动联动、开关生效
- [ ] 问答出现 Critic 校验（问一个论文里不存在的数值 → fail 拒答）
- [ ] 首页「版本对比」显示 BLEU 41.0→41.8、参考文献 36→40
- [ ] 首页「未来方向」显示抽取的 idea
