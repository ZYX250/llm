<template>
  <div class="pdf-reader">
    <div v-if="error" class="pr-error">
      {{ error }}
      <button class="btn small" @click="load">重试</button>
    </div>
    <div class="pr-toolbar">
      <button class="btn small" :disabled="page <= 1" @click="go(-1)">←</button>
      <span>第 {{ page }} / {{ total }} 页</span>
      <button class="btn small" :disabled="page >= total" @click="go(1)">→</button>
      <button class="btn small" @click="zoom(-0.2)">−</button>
      <span>{{ Math.round(scale * 100) }}%</span>
      <button class="btn small" @click="zoom(0.2)">＋</button>
      <span v-if="continuous" class="pr-mode-tip">连续滚动 · 按需渲染</span>
    </div>
    <div ref="wrap" class="pr-canvas-wrap" @scroll="onScroll">
      <template v-if="continuous">
        <div v-for="n in total" :key="n" class="pr-page" :data-page="n" :style="{ minHeight: pageHeight + 'px' }">
          <canvas v-if="rendered[n]" :ref="(el) => setCanvas(n, el)"></canvas>
          <div v-else class="pr-page-holder">第 {{ n }} 页 · 滚动到此处加载</div>
        </div>
      </template>
      <canvas v-else ref="canvas"></canvas>
    </div>
  </div>
</template>

<script lang="ts">
import { defineComponent, markRaw } from 'vue'
// PDF.js 渲染（原版版式）。单页模式与连续滚动懒加载模式共用一套文档句柄。
// 版本锁定 pdfjs-dist 4.10.38：worker 为 build/pdf.worker.min.mjs（v4 命名）。
import * as pdfjsLib from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl
;(window as any).pdfjsLib = pdfjsLib

export default defineComponent({
  name: 'PdfReader',
  props: {
    src: { type: String, required: true },
    continuous: { type: Boolean, default: false },
    initialPage: { type: Number, default: 1 },
  },
  emits: ['page'],
  data() {
    return {
      doc: null as any,
      page: 1,
      total: 0,
      scale: 1.2,
      busy: false,
      error: '',
      rendered: {} as Record<number, any>,
      rendering: {} as Record<number, boolean>,
      pageCanvases: {} as Record<number, HTMLCanvasElement>,
      pageHeight: 600,
      observer: null as any,
      scrollTimer: 0 as any,
    }
  },
  methods: {
    async load() {
      if (!this.src) return
      this.error = ''
      try {
        if (this.observer) { this.observer.disconnect(); this.observer = null }
        if (this.doc && this.doc.destroy) {
          try { await this.doc.destroy() } catch { /* ignore */ }
        }
        this.rendered = {}; this.rendering = {}; this.pageCanvases = {}
        this.doc = markRaw(await pdfjsLib.getDocument(this.src).promise)
        this.total = this.doc.numPages
        this.page = Math.max(1, Math.min(this.total, Number(this.initialPage) || 1))
        await this.$nextTick()
        // 初始按容器宽度自适应，双栏/单栏都能完整看到一页
        try {
          const wrap = this.$refs.wrap as HTMLElement
          const pg = await this.doc.getPage(1)
          const vp = pg.getViewport({ scale: 1 })
          if (wrap && wrap.clientWidth && vp.width) {
            this.scale = Math.max(0.5, Math.min(3, (wrap.clientWidth - 28) / vp.width))
          }
          this.pageHeight = Math.floor(vp.height * this.scale)
        } catch { /* ignore */ }
        if (this.continuous) {
          await this.setupObserver()
          this.scrollToPage(this.page)
        } else {
          await this.render()
        }
      } catch (e: any) {
        this.error = 'PDF 加载失败：' + ((e && e.message) || e)
      }
    },
    // ---------- 单页模式 ----------
    async render() {
      if (!this.doc || this.busy) return
      this.busy = true
      try {
        const pg = await this.doc.getPage(this.page)
        const viewport = pg.getViewport({ scale: this.scale })
        const canvas = this.$refs.canvas as HTMLCanvasElement
        if (!canvas) return
        const dpr = window.devicePixelRatio || 1
        canvas.width = Math.floor(viewport.width * dpr)
        canvas.height = Math.floor(viewport.height * dpr)
        canvas.style.width = Math.floor(viewport.width) + 'px'
        canvas.style.height = Math.floor(viewport.height) + 'px'
        const ctx = canvas.getContext('2d')
        if (!ctx) return
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
        await pg.render({ canvasContext: ctx, viewport }).promise
      } catch (e: any) {
        this.error = '渲染失败：' + ((e && e.message) || e)
      } finally { this.busy = false }
    },
    // ---------- 连续滚动懒加载 ----------
    setCanvas(n: number, el: any) {
      if (el) this.pageCanvases[n] = el
      else delete this.pageCanvases[n]
    },
    async setupObserver() {
      if (this.observer) { this.observer.disconnect(); this.observer = null }
      if (!this.continuous) return
      const wrap = this.$refs.wrap as HTMLElement
      if (!wrap || typeof IntersectionObserver === 'undefined') return
      await this.$nextTick()
      const io = new IntersectionObserver((entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue
          const n = Number((e.target as HTMLElement).dataset.page)
          if (n) this.renderPage(n)
        }
      }, { root: wrap, rootMargin: '800px 0px' })
      this.observer = io
      for (const el of Array.from(wrap.querySelectorAll('.pr-page'))) io.observe(el)
    },
    async renderPage(n: number) {
      if (!this.doc || !this.continuous || this.rendering[n]) return
      if (this.rendered[n] === 'done') return
      this.rendering = { ...this.rendering, [n]: true }
      if (!this.rendered[n]) {
        this.rendered = { ...this.rendered, [n]: 'mounted' }
        await this.$nextTick()
      }
      const canvas = this.pageCanvases[n]
      if (!canvas) { this.rendering = { ...this.rendering, [n]: false }; return }
      try {
        const pg = await this.doc.getPage(n)
        const viewport = pg.getViewport({ scale: this.scale })
        const dpr = window.devicePixelRatio || 1
        canvas.width = Math.floor(viewport.width * dpr)
        canvas.height = Math.floor(viewport.height * dpr)
        canvas.style.width = Math.floor(viewport.width) + 'px'
        canvas.style.height = Math.floor(viewport.height) + 'px'
        const ctx = canvas.getContext('2d')
        if (ctx) {
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
          await pg.render({ canvasContext: ctx, viewport }).promise
        }
        this.rendered = { ...this.rendered, [n]: 'done' }
      } catch (e: any) {
        this.error = '第 ' + n + ' 页渲染失败：' + ((e && e.message) || e)
      }
      this.rendering = { ...this.rendering, [n]: false }
    },
    async resetAndRender() {
      if (this.observer) { this.observer.disconnect(); this.observer = null }
      this.rendered = {}; this.rendering = {}; this.pageCanvases = {}
      await this.$nextTick()
      if (this.continuous) {
        await this.setupObserver()
        this.scrollToPage(this.page)
      } else {
        await this.render()
      }
    },
    async scrollToPage(n: number) {
      const target = Math.max(1, Math.min(this.total || 1, n))
      this.setPage(target)
      await this.$nextTick()
      const wrap = this.$refs.wrap as HTMLElement
      if (!wrap) return
      const block = wrap.querySelector(`[data-page="${target}"]`) as HTMLElement
      if (block) {
        const r = block.getBoundingClientRect()
        const wr = wrap.getBoundingClientRect()
        wrap.scrollTop += r.top - wr.top
      }
    },
    setPage(n: number) {
      if (this.page !== n) {
        this.page = n
        this.$emit('page', n)
      }
    },
    onScroll(e: any) {
      if (!this.continuous) return
      if (this.scrollTimer) return
      this.scrollTimer = setTimeout(() => {
        this.scrollTimer = 0
        const wrap = e.target as HTMLElement
        if (!wrap) return
        const wr = wrap.getBoundingClientRect()
        for (const b of Array.from(wrap.querySelectorAll('.pr-page')) as HTMLElement[]) {
          const r = b.getBoundingClientRect()
          if (r.bottom > wr.top + 80) {
            const n = Number(b.dataset.page)
            if (n) this.setPage(n)
            break
          }
        }
      }, 80)
    },
    async go(d: number) {
      if (!this.total) return
      const target = Math.max(1, Math.min(this.total, this.page + d))
      if (this.continuous) await this.scrollToPage(target)
      else { this.setPage(target); await this.render() }
    },
    async zoom(d: number) {
      this.scale = Math.max(0.5, Math.min(3, this.scale + d))
      await this.resetAndRender()
    },
  },
  watch: {
    src() {
      this.page = 1
      this.load()
    },
    initialPage(v: number) {
      if (!v || v === this.page) return
      if (this.continuous) this.scrollToPage(v)
      else { this.page = v; this.render() }
    },
    continuous() {
      this.resetAndRender()
    },
  },
  mounted() { this.load() },
  beforeUnmount() {
    if (this.observer) { this.observer.disconnect(); this.observer = null }
    if (this.scrollTimer) clearTimeout(this.scrollTimer)
    try { if (this.doc && this.doc.destroy) this.doc.destroy() } catch { /* ignore */ }
  },
})
</script>

<style scoped>
.pdf-reader { width: 100%; height: 100%; display: flex; flex-direction: column; }
.pr-toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; flex-shrink: 0; }
.pr-mode-tip { font-size: 11px; color: #8a94b8; margin-left: 4px; }
.pr-error { color: #a44; font-size: 12px; margin-bottom: 6px; }
.pr-canvas-wrap { flex: 1; min-height: 0; overflow: auto; background: #f3f5f9; border: 1px solid #dde3ef; border-radius: 6px; text-align: center; padding: 12px; }
canvas { margin: 0 auto; box-shadow: 0 4px 14px rgba(30, 50, 100, .15); display: block; }
.pr-page { display: flex; align-items: center; justify-content: center; margin: 0 auto 14px; max-width: 100%; }
.pr-page-holder { font-size: 12px; color: #98a0bb; padding: 40px 0; }
</style>
