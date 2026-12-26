# 演示与复现环境说明

> 本次提交的演示交付以 **2.2 演示视频**为准（视频在官网单独上传，不放进代码包/仓库）；按评审组说明，提供演示视频的情况下无需另附公网常驻地址。
> 本说明供评委核验环境可复现性：给出本地一键复现方式，以及可选的公网常驻部署方式。

## 一、一键本地复现（推荐）

```bash
cp backend/.env.example backend/.env   # 填入 DASHSCOPE_API_KEY
docker compose up --build
```

或在本机依次运行 `start-backend.ps1` 与前端 `npm run dev`（详见 `README.md`）。前端默认 `http://localhost:5173`，后端 API 为 `http://localhost:8000`。仓库不含论文数据（`backend/papers/` 不进提交包），可用 `pdf/` 内官方测试 PDF 现场上传入库。

## 二、评审只读核对接口

在 `.env` 中配置 `REVIEWER_TOKEN` 后，以下只读端点可用于核对系统内部判定依据（本地复现环境同样可用）：

- `/api/reviewer/info?token=<令牌>`：检索排名、RRF 融合参数与索引元信息
- `/api/reviewer/search`、`/api/reviewer/qa`、`/api/reviewer/graph`：引用判定明细、图谱边来源

未配置令牌时返回 503，不泄露内部信息。

## 三、可选：部署公网常驻演示

如需提供固定公网地址，在 Ubuntu 22.04（2 核 2G，放行 22/80）上执行：

```bash
rsync -avz --exclude '.venv' --exclude 'node_modules' --exclude '.cache' \
  --exclude '.git' --exclude '*.log' \
  /path/to/llm_competition/ root@<服务器公网IP>:/opt/llm_competition/
sudo bash /opt/llm_competition/deploy_server.sh
```

部署流程安装 Node 22 与系统依赖、建立 Python 虚拟环境、生成后端 `.env`（API Key 交互式输入，不进仓库）、构建前端静态包、注册 `systemd` 服务（开机自启 / 崩溃自愈）、配置 nginx 反代 `/api/` → uvicorn:8000（SSE 关闭缓冲）并执行健康检查；后端启动自动加载 `papers/` 下已入库论文。服务运维细节见 `deploy_server.sh` 注释，CI 复现见 `.github/workflows/ci.yml`。

## 四、验收要点

| 演示项 | 操作 | 预期效果 |
|---|---|---|
| 语义去重 | 上传同一论文的 v1 与 v7 | 识别为同论文不同版本，提示重复并给出版本策略 |
| 引用图谱 | 上传存在引用关系的后续论文 | 图谱出现带 evidence 的边，而非孤立节点 |
| 抗幻觉拒答 | 询问原文不存在的具体数值 | 引用/数值校验判未通过，输出程序判定拒答 |
