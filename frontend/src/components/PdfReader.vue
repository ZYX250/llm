<template>
  <div class="pdf-reader">
    <div v-if="error" class="pr-error">
      {{ error }}
      <button class="btn small" @click="retry">重试</button>
    </div>
    <div class="pr-toolbar">
      <button class="btn small" :disabled="page <= 1" @click="go(-1)">←</button>
      <span>第 {{ page }} / {{ total }} 页</span>
      <button class="btn small" :disabled="page >= total" @click="go(1)">→</button>
      <button class="btn small" @click="zoom(-0.2)">−</button>
      <span>{{ Math.round(scale * 100) }}%</span>
      <button class="btn small" @click="zoom(0.2)">＋</button>
    </div>
    <div ref="wrap" class="pr-canvas-wrap">
      <canvas ref="canvas"></canvas>
    </div>
  </div>
</template>

<script>
// PDF.js 单页渲染（原版版式）。文字选中/引用跳转、划词翻译走「原文/中英对照」文字模式。
// 版本锁定 pdfjs-dist 4.10.38：worker 为 build/pdf.worker.min.mjs（v4 命名）。
// 若升级到 v5+，把下面的 worker 路径改为 pdfjs-dist/build/pdf.worker.mjs。
import * as pdfjsLib from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;

export default {
  name: "PdfReader",
  props: { src: { type: String, required: true } },
  data() { return { doc: null, page: 1, total: 0, scale: 1.2, busy: false, error: "" }; },
  methods: {
    async load() {
      if (!this.src) return;
      this.error = "";
      try {
        if (this.doc && this.doc.destroy) {
          try { this.doc.destroy(); } catch (e) { /* ignore */ }
        }
        this.doc = await pdfjsLib.getDocument(this.src).promise;
        this.total = this.doc.numPages;
        this.page = 1;
        await this.$nextTick();
        // 初始按容器宽度自适应，双栏/单栏都能完整看到一页
        try {
          const wrap = this.$refs.wrap;
          const pg = await this.doc.getPage(1);
          const vp = pg.getViewport({ scale: 1 });
          if (wrap && wrap.clientWidth && vp.width) {
            this.scale = Math.max(0.5, Math.min(3, (wrap.clientWidth - 28) / vp.width));
          }
        } catch (e) { /* ignore */ }
        await this.render();
      } catch (e) {
        this.error = "PDF 加载失败：" + ((e && e.message) || e);
      }
    },
    async render() {
      if (!this.doc || this.busy) return;
      this.busy = true;
      try {
        const pg = await this.doc.getPage(this.page);
        const viewport = pg.getViewport({ scale: this.scale });
        const canvas = this.$refs.canvas;
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.floor(viewport.width * dpr);
        canvas.height = Math.floor(viewport.height * dpr);
        canvas.style.width = Math.floor(viewport.width) + "px";
        canvas.style.height = Math.floor(viewport.height) + "px";
        const ctx = canvas.getContext("2d");
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        await pg.render({ canvasContext: ctx, viewport }).promise;
      } catch (e) {
        this.error = "渲染失败：" + ((e && e.message) || e);
      } finally { this.busy = false; }
    },
    async go(d) { if (!this.total) return; this.page = Math.max(1, Math.min(this.total, this.page + d)); await this.render(); },
    async zoom(d) { this.scale = Math.max(0.5, Math.min(3, this.scale + d)); await this.render(); },
    retry() { this.load(); }
  },
  watch: { src() { this.page = 1; this.load(); } },
  mounted() { this.load(); },
  beforeUnmount() {
    try { if (this.doc && this.doc.destroy) this.doc.destroy(); } catch (e) { /* ignore */ }
  }
};
</script>

<style scoped>
.pdf-reader { width: 100%; height: 100%; display: flex; flex-direction: column; }
.pr-toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; flex-shrink: 0; }
.pr-error { color: #a44; font-size: 12px; margin-bottom: 6px; }
.pr-canvas-wrap { flex: 1; min-height: 0; overflow: auto; background: #f3f5f9; border: 1px solid #dde3ef; border-radius: 6px; text-align: center; padding: 12px; }
canvas { margin: 0 auto; box-shadow: 0 4px 14px rgba(30, 50, 100, .15); display: block; }
</style>
