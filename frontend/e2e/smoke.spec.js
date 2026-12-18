// Playwright 冒烟测试（需：npm i -D @playwright/test && npx playwright install chromium）
// 前置：后端已启动（8000），且已上传 v1/v7 两篇论文。
import { test, expect } from "@playwright/test";

test("首页加载与六大模块导航可见", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("科研助手 Agent 系统")).toBeVisible();
  for (const mod of ["文献库", "智能问答", "双语阅读", "检索追踪", "引用图谱", "写作Copilot"]) {
    await expect(page.getByRole("button", { name: new RegExp(mod) }).first()).toBeVisible();
  }
});

test("智能问答返回来源锚点与 Critic 校验", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /智能问答/ }).first().click();
  await page.getByPlaceholder(/提问/).fill("这篇论文的β1/β2 超参数是多少？");
  await page.getByRole("button", { name: /提问/ }).click();
  await expect(page.getByText(/引用校验|Critic 校验/).first()).toBeVisible({ timeout: 30000 });
});

test("阅读页支持原版PDF与中英对照切换", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /双语阅读/ }).first().click();
  await expect(page.getByText("开始阅读")).toBeVisible();
  // 选择论文后出现阅读工具栏
  const first = page.locator(".rw-item").first();
  if (await first.count()) {
    await first.click();
    await expect(page.getByRole("button", { name: "原版PDF" })).toBeVisible();
    await expect(page.getByRole("button", { name: "中英对照" })).toBeVisible();
  }
});

test("首页快捷操作存在版本对比与未来方向", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "版本对比" })).toBeVisible();
  await expect(page.getByRole("button", { name: "未来方向" })).toBeVisible();
});

test("Agent 规划接口可返回工具计划", async ({ request }) => {
  const r = await request.get("http://localhost:8000/agent/plan?q=" + encodeURIComponent("对比 BERT 与 Transformer"));
  expect(r.ok()).toBeTruthy();
  const body = await r.json();
  expect(body.ok).toBeTruthy();
  expect(body.plan.steps.length).toBeGreaterThan(0);
});
