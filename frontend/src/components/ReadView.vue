<template>
  <section class="panel">
    <div class="panel-head">
      <h2><span class="m-ico" style="background:linear-gradient(135deg,#e8f1ff,#cde4ff)">📖</span> 模块三 · 版式感知阅读与翻译</h2>
      <div class="head-right">
        <span class="info">已入库 {{ papers.length }} 篇</span>
        <div class="paper-pick">
          <span class="pick-ico">📄</span>
          <select class="sel" v-model="readPaper" @change="loadRead">
            <option value="">选择论文…</option>
            <option v-for="p in papers" :key="p.id" :value="p.id">{{ p.title }}</option>
          </select>
        </div>
      </div>
    </div>

    <!-- ===== 未选择：引导面板 ===== -->
    <div v-if="!readData" class="read-welcome">
      <div class="rw-stats">
        <div class="mini-stat"><div class="ms-num">{{ papers.length }}</div><div class="ms-label">可用论文</div></div>
        <div class="mini-stat"><div class="ms-num">{{ totalPages }}</div><div class="ms-label">可读总页数</div></div>
        <div class="mini-stat"><div class="ms-num">{{ maxPages }}</div><div class="ms-label">最长论文页数</div></div>
        <div class="mini-stat"><div class="ms-num">{{ avgPages }}</div><div class="ms-label">平均论文页数</div></div>
      </div>

      <div class="rw-features">
        <div class="rwf-card"><div class="rwf-ico">📑</div><div class="rwf-t">目录导航</div><div class="rwf-s">标题树一键跳转到任意章节</div></div>
        <div class="rwf-card"><div class="rwf-ico">🔄</div><div class="rwf-t">中英对照</div><div class="rwf-s">原文与译文逐页双栏对照</div></div>
        <div class="rwf-card"><div class="rwf-ico">🔗</div><div class="rwf-t">双向引用跳转</div><div class="rwf-s">正文 [n] ↔ References 条目互跳</div></div>
        <div class="rwf-card"><div class="rwf-ico">🧮</div><div class="rwf-t">公式与表格</div><div class="rwf-s">KaTeX 渲染公式 + 表格原样展示</div></div>
      </div>

      <div class="rw-list-title">📚 从文献库选择要阅读的论文</div>
      <div v-if="papers.length" class="rw-list">
        <div v-for="p in papers" :key="p.id" class="rw-item" @click="gotoReadPaper(p.id)">
          <span class="rw-file">{{ p.filename }}</span>
          <span class="rw-name">{{ p.title }}</span>
          <span class="rw-meta">{{ p.page_count }} 页 · {{ isOcr(p) ? '扫描件' : '矢量版' }}</span>
          <span class="rw-go">开始阅读 →</span>
        </div>
      </div>
      <div v-else class="empty">文献库暂无论文，请先在「📁 文献库」上传 PDF</div>
    </div>

    <!-- ===== 已选择：阅读界面 ===== -->
    <div v-if="readData">
      <div class="paper-info-bar">
        <div class="pi-left">
          <div class="pi-title">{{ readData.title || readPaper }}</div>
          <div class="pi-meta">{{ readData.total_pages }} 页 · 标题树目录 · 当前第 {{ readPage }} 页</div>
        </div>
        <div class="pi-tools">
          <span class="font-ctl" title="正文字号">
            <button class="font-btn sm" @click="changeFont(-1)" title="缩小字号">A</button>
            <span class="font-val">{{ fontSize }}</span>
            <button class="font-btn lg" @click="changeFont(1)" title="放大字号">A</button>
          </span>
          <span class="jump-ctl">
            <input type="number" v-model.number="readJump" min="1" :max="readData.total_pages" class="jump-in" placeholder="页码" @keyup.enter="jumpToPage" />
            <button class="font-btn go" @click="jumpToPage" title="跳转到该页">→</button>
          </span>
        </div>
      </div>

      <div class="progress-wrap">
        <div class="progress-bar"><div class="progress-fill" :style="{ width: readProgress + '%' }"></div></div>
        <span class="progress-txt">已读 {{ readLoadedTo || readPage }} / {{ readData.total_pages }} 页（{{ readProgress }}%）</span>
      </div>

      <div class="read-layout">
        <div class="read-toc">
          <div class="toc-title">📑 目录导航</div>
          <div v-for="(h, hi) in tocEntries" :key="hi" class="toc-item" :class="[{cur: h.page===readPage}, 'lv' + (h.level || 1)]" @click="gotoPage(h.page)">
            <span class="toc-idx">{{ h.page }}</span>
            <span class="toc-t">{{ h.title || "概览生成中…" }}</span>
          </div>
          <div class="toc-empty" v-if="!tocEntries.length">尚未读取论文页信息</div>

          <!-- 参考文献：点击条目 → 跳回正文 [n] 引用位置 -->
          <div class="refs-panel">
            <div class="toc-title">📚 参考文献 <span class="toc-sub">点击跳到正文引用</span></div>
            <div class="refs-scroll" ref="refsList">
              <div v-for="r in readRefs" :key="r.idx" class="ref-item"
                   :class="{ cur: String(r.idx) === String(refHighlight) }"
                   :data-ref="r.idx" @click="jumpToCitation(r.idx)">
                <b>[{{ r.idx }}]</b> {{ r.text }}
              </div>
            </div>
            <div class="toc-empty" v-if="!readRefs.length">未抽取到参考文献</div>
          </div>
        </div>

        <div class="read-main" @mouseup="onReadMouseUp" @click="onReadClick">
          <div class="read-toolbar">
            <button class="btn small" @click="prevPage">← 上一页</button>
            <span>第 {{ readPage }} / {{ readData.total_pages }} 页</span>
            <button class="btn small" @click="nextPage">下一页 →</button>
            <span class="mode-toggle">
              <button class="btn small" :class="{active: mode==='single'}" @click="mode='single'">原文</button>
              <button class="btn small" :class="{active: mode==='pdf'}" @click="mode='pdf'">原版PDF</button>
              <button class="btn small" :class="{active: mode==='dual'}" @click="mode='dual'">中英对照</button>
            </span>
            <label class="sync-tgl"><input type="checkbox" v-model="syncScroll" /> 联动滚动</label>
            <label class="sync-tgl"><input type="checkbox" v-model="continuous" @change="onContinuousChange" /> 连续滚动</label>
          </div>

          <div class="dual" v-if="mode==='dual'">
            <div class="col en"><div class="col-label">原文（EN）</div>
              <div class="col-body paper-text" ref="enCol" :style="{ fontSize: fontSize+'px' }" @scroll="onEnScroll">
                <p v-for="(para, pi) in fmtPars(readCurrent)" :key="'en'+pi" v-html="renderReadHtml(para)"></p>
              </div>
            </div>
            <div class="col zh"><div class="col-label">译文（ZH）</div>
              <div class="col-body paper-text" ref="zhCol" :style="{ fontSize: fontSize+'px' }" @scroll="onZhScroll">
                <template v-if="readTranslated">
                  <p v-for="(para, pi) in fmtPars(cleanMd(readTranslated))" :key="'zh'+pi">{{ para }}</p>
                </template>
                <template v-else>
                  <span v-if="translating">翻译中…</span>
                  <button v-else class="btn small translate-inline" @click="translatePage">📝 翻译本页（中英对照）</button>
                </template>
              </div>
            </div>
          </div>

          <div class="col pdf-col" v-else-if="mode==='pdf'">
            <PdfReader :src="'/api/papers/' + readPaper + '/file'" :continuous="continuous"
                       :initial-page="readPage" @page="onPdfPage" />
          </div>

          <div class="col single-body" v-else ref="readScroll" @scroll="onReadScroll">
            <div v-for="pg in readPages" :key="pg.page" class="page-block" :data-page="pg.page">
              <div class="page-block-title">第 {{ pg.page }} 页</div>
              <p v-for="(para, pi) in fmtPars(pg.text)" :key="'p' + pi" v-html="renderReadHtml(para)"></p>
              <div class="math-strip" v-if="pg.formulas && pg.formulas.length">
                <div class="math-title">🧮 本页公式（KaTeX）</div>
                <div v-for="(f, fi) in pg.formulas" :key="'f' + fi" class="math-block" v-html="renderFormula(f.latex)"></div>
              </div>
              <div class="tbl-strip" v-if="pg.tables && pg.tables.length">
                <div v-for="(tb, ti) in pg.tables" :key="'t' + ti">
                  <div class="tbl-caption">表 · p{{ tb.page }}</div>
                  <table class="tbl">
                    <tr v-for="(row, ri) in tb.data" :key="ri">
                      <td v-for="(c, ci) in row" :key="ci">{{ c }}</td>
                    </tr>
                  </table>
                </div>
              </div>
            </div>
            <div v-if="loadingMore" class="hr-loading-body">加载后续页面…</div>
            <button v-if="readLoadedTo < (readData.total_pages || 0)" class="btn small load-more" :disabled="loadingMore" @click="loadMore">
              加载更多页（已到第 {{ readLoadedTo }} 页）
            </button>
          </div>

          <div v-if="citeNotice" class="cite-notice">{{ citeNotice }}</div>
        </div>
      </div>

      <Teleport to="body">
        <div v-if="showSelPop" class="sel-pop" :style="{ left: selPos.x + 'px', top: selPos.y + 'px' }">
          <div class="sel-pop-head">🈯 划词翻译 <button class="sel-pop-close" @click="closeSelPop">×</button></div>
          <div class="sel-pop-body">{{ selText }}</div>
          <div v-if="selTrans" class="sel-pop-trans">{{ selTrans }}</div>
          <button v-else class="btn small" :disabled="selBusy" @click="translateSelection">{{ selBusy ? "翻译中…" : "翻译选中文字" }}</button>
        </div>
        <div v-if="citePop" class="cite-pop" :style="{ left: citePop.x + 'px', top: citePop.y + 'px' }">
          <div class="cite-pop-head">📚 参考文献 [{{ citePop.n }}] <button class="sel-pop-close" @click="citePop = null">×</button></div>
          <div class="cite-pop-body">{{ citePop.text }}</div>
          <button class="btn small" @click="focusRef(citePop.n)">在参考文献列表中定位</button>
        </div>
      </Teleport>
    </div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import PdfReader from './PdfReader.vue'
import { api, esc, isOcr } from '../api'
import { appStore } from '../store'
import { renderFormula } from '../markdown'

export default defineComponent({
  name: 'ReadView',
  components: { PdfReader },
  data() {
    return {
      readPaper: '', readData: null as any, readPage: 1, readCurrent: '',
      readTranslated: '', mode: 'single', translating: false,
      fontSize: 14, readJump: 1, pageSums: [] as any[],
      selText: '', selTrans: '', selPos: { x: 0, y: 0 }, selBusy: false, showSelPop: false,
      readRefs: [] as any[], citePop: null as any, syncScroll: true, syncing: false,
      continuous: true, windowSize: 5,
      readPages: [] as any[], readLoadedTo: 0, loadingMore: false,
      highlightRef: 0, refHighlight: 0, citeNotice: '',
    }
  },
  computed: {
    papers(): any[] { return appStore.papers },
    totalPages(): number { return this.papers.reduce((s: number, p: any) => s + (p.page_count || 0), 0) },
    maxPages(): number { return this.papers.reduce((m: number, p: any) => Math.max(m, p.page_count || 0), 0) },
    avgPages(): number { return this.papers.length ? Math.round(this.totalPages / this.papers.length) : 0 },
    tocEntries(): any[] {
      const hs = this.filteredHeadings
      if (hs.length) return hs.map((h: any) => ({ page: h.real_page || h.page || 1, title: h.title, level: h.level || 1 }))
      if (this.pageSums.length) return this.pageSums.map((s: any) => ({ page: s.page, title: s.summary, level: 1 }))
      const total = (this.readData && this.readData.total_pages) || 0
      return Array.from({ length: total }, (_: any, i: number) => ({ page: i + 1, title: '', level: 1 }))
    },
    filteredHeadings(): any[] {
      return ((this.readData && this.readData.headings) || []).filter((h: any) => {
        const t = (h.title || '').trim()
        if (!t) return false
        if (/^\d+([.:]\d+)*$/.test(t)) return false
        if (/^arxiv:/i.test(t) || /^\[stat\.ml/i.test(t) || /\d{1,2}\s+(jul|jan|feb|mar|apr|may|jun|aug|sep|oct|nov|dec)/i.test(t)) return false
        if (t.length < 2) return false
        return true
      }).slice(0, 60)
    },
    readProgress(): number {
      if (!this.readData || !this.readData.total_pages) return 0
      return Math.round(((this.readLoadedTo || this.readPage) / this.readData.total_pages) * 100)
    },
  },
  methods: {
    renderFormula, isOcr,
    async loadRead() {
      if (!this.readPaper) return
      this.readPage = 1; this.readJump = 1; this.readTranslated = ''
      await this.fetchRead()
      await this.fetchPageSums()
    },
    gotoReadPaper(id: string) { this.readPaper = id; this.loadRead() },
    changeFont(d: number) { this.fontSize = Math.min(22, Math.max(12, this.fontSize + d)) },
    jumpToPage() { if (this.readData) this.gotoPage(this.readJump) },
    async fetchPageSums() {
      this.pageSums = []
      if (!this.readPaper) return
      try {
        const r = await api(`/papers/${this.readPaper}/page-summaries`)
        if (r && r.ok) this.pageSums = r.items || []
      } catch { /* 概览失败不影响正文 */ }
    },
    _decorate(pages: any[], r: any): any[] {
      const formulas = r.formulas || []
      const tables = r.tables || []
      return pages.map((pg: any) => ({
        ...pg,
        formulas: formulas.filter((f: any) => f.page === pg.page),
        tables: tables.filter((t: any) => t.page === pg.page),
      }))
    },
    async fetchRead() {
      const size = this.continuous ? this.windowSize : 1
      const r = await api(`/papers/${this.readPaper}/read?page=${this.readPage}&size=${size}`)
      if (!r.ok) return
      this.readData = r
      this.readRefs = r.references || []
      this.readPages = this._decorate(r.pages || [], r)
      this.readLoadedTo = this.readPages.length ? this.readPages[this.readPages.length - 1].page : this.readPage
      const cur = this.readPages.find((p: any) => p.page === this.readPage) || this.readPages[0]
      this.readCurrent = (cur && cur.text) || '（无文本，可能为扫描页）'
    },
    async loadMore() {
      if (this.loadingMore || !this.continuous || !this.readData) return
      if (this.readLoadedTo >= (this.readData.total_pages || 0)) return
      this.loadingMore = true
      try {
        const r = await api(`/papers/${this.readPaper}/read?page=${this.readLoadedTo + 1}&size=${this.windowSize}`)
        if (r && r.ok) {
          const have = new Set(this.readPages.map((p: any) => p.page))
          for (const pg of this._decorate(r.pages || [], r)) {
            if (!have.has(pg.page)) this.readPages.push(pg)
          }
          if (this.readPages.length) this.readLoadedTo = this.readPages[this.readPages.length - 1].page
          if (r.references && r.references.length) this.readRefs = r.references
        }
      } catch { /* 保持已加载页面 */ }
      this.loadingMore = false
    },
    onReadScroll(e: any) {
      const el = e.target as HTMLElement
      if (!el || !this.continuous) return
      // 可视区域顶部所在的页 = 当前页（连续滚动时翻译/进度以此为准）
      const wrect = el.getBoundingClientRect()
      const blocks = Array.from(el.querySelectorAll('.page-block')) as HTMLElement[]
      let cur: HTMLElement | null = null
      for (const b of blocks) {
        const r = b.getBoundingClientRect()
        if (r.bottom > wrect.top + 60) { cur = b; break }
      }
      if (cur) {
        const pg = Number(cur.getAttribute('data-page'))
        if (pg && pg !== this.readPage) {
          this.readPage = pg
          this.readJump = pg
          this.readTranslated = ''
          const found = this.readPages.find((p: any) => p.page === pg)
          if (found) this.readCurrent = found.text || ''
        }
      }
      if (el.scrollHeight - el.scrollTop - el.clientHeight < 320) this.loadMore()
    },
    async onContinuousChange() {
      await this.fetchRead()
    },
    prevPage() { if (this.readPage > 1) this.gotoPage(this.readPage - 1) },
    nextPage() { if (this.readData && this.readPage < this.readData.total_pages) this.gotoPage(this.readPage + 1) },
    onPdfPage(n: number) {
      const p = Number(n) || 1
      this.readPage = p
      this.readJump = p
    },
    async gotoPage(pg: number) {
      if (!this.readData) return
      const total = this.readData.total_pages || 1
      this.readPage = Math.max(1, Math.min(total, Number(pg) || 1))
      this.readJump = this.readPage
      this.readTranslated = ''
      await this.fetchRead()
      this.$nextTick(() => {
        const wrap = this.$refs.readScroll as HTMLElement
        if (wrap) wrap.scrollTop = 0
      })
    },
    async translatePage() {
      this.translating = true
      const r = await api('/translate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: (this.readCurrent || '').slice(0, 4000) }),
      })
      this.translating = false
      if (r.ok) { this.readTranslated = r.translated; this.mode = 'dual' }
    },
    popupPosition(x: number, y: number, above = 0) {
      const margin = 12
      const width = Math.min(320, window.innerWidth - margin * 2)
      const height = 280
      const left = Math.max(margin, Math.min(x, window.innerWidth - width - margin))
      let top = y
      if (top + height > window.innerHeight - margin) {
        top = above > 0 ? above - height - 10 : window.innerHeight - height - margin
      }
      return { x: left, y: Math.max(margin, top) }
    },
    onReadMouseUp(e: any) {
      const selection = window.getSelection ? window.getSelection() : null
      const sel = selection ? selection.toString().trim() : ''
      if (sel && sel.length > 1 && sel.length < 500) {
        let x = e.clientX
        let y = e.clientY + 12
        let above = 0
        try {
          if (selection && selection.rangeCount > 0) {
            const rect = selection.getRangeAt(0).getBoundingClientRect()
            if (rect && (rect.width || rect.height)) {
              x = rect.left
              y = rect.bottom + 10
              above = rect.top
            }
          }
        } catch {
          // 选区跨节点时退回鼠标位置
        }
        this.selText = sel
        this.selPos = this.popupPosition(x, y, above)
        this.selTrans = ''; this.selBusy = false; this.showSelPop = true
      } else if (!(e.target && e.target.closest && e.target.closest('.sel-pop'))) {
        this.showSelPop = false
      }
    },
    async translateSelection() {
      if (!this.selText || this.selBusy) return
      this.selBusy = true; this.selTrans = ''
      const r = await api('/translate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: this.selText }),
      })
      this.selBusy = false
      this.selTrans = r.translated || r.msg || '翻译失败'
    },
    closeSelPop() { this.showSelPop = false; this.selText = ''; this.selTrans = '' },
    // 正文渲染：转义 -> 引用标记（可高亮）-> 行内公式 KaTeX
    renderReadHtml(t: string): string {
      if (!t) return ''
      let html = esc(t)
      html = html.replace(/\[(\d{1,3})\]/g, (m: string, n: string) => {
        const cls = 'cite' + (Number(n) === this.highlightRef ? ' cite-hl' : '')
        return `<span class="${cls}" data-n="${n}">[${n}]</span>`
      })
      const katex: any = typeof window !== 'undefined' ? (window as any).katex : null
      if (katex && katex.renderToString) {
        html = html.replace(/\\\(([\s\S]*?)\\\)|\$([^$\n]+?)\$/g, (m: string, a: string, b: string) => {
          try {
            return katex.renderToString(a || b, { throwOnError: false })
          } catch {
            return m
          }
        })
      }
      return html
    },
    onReadClick(e: any) {
      const el = e.target && e.target.closest ? e.target.closest('.cite') : null
      if (!el) return
      const n = parseInt(el.getAttribute('data-n'), 10)
      const ref = this.readRefs.find((r: any) => String(r.idx) === String(n)) || this.readRefs[n - 1]
      this.citePop = { n, text: ref ? ref.text : '未找到该参考文献条目', ...this.popupPosition(e.clientX, e.clientY + 12) }
      this.focusRef(n)
    },
    focusRef(n: number) {
      this.refHighlight = Number(n)
      this.$nextTick(() => {
        const box = this.$refs.refsList as HTMLElement
        if (!box) return
        const el = box.querySelector(`[data-ref="${n}"]`) as HTMLElement
        if (el) el.scrollIntoView({ block: 'nearest' })
      })
    },
    async jumpToCitation(idx: any) {
      const n = Number(idx)
      if (!this.readPaper) return
      this.focusRef(n)
      const r = await api(`/papers/${this.readPaper}/cite/${n}`)
      if (!r || !r.ok) return
      const occ = r.occurrences || []
      if (!occ.length) {
        this.citeNotice = `正文未找到 [${n}] 引用标记（可能使用作者-年份引用）`
        return
      }
      this.citeNotice = ''
      this.highlightRef = n
      await this.gotoPage(occ[0].page)
      this.$nextTick(() => {
        const wrap = this.$refs.readScroll as HTMLElement
        if (!wrap) return
        const el = wrap.querySelector('.cite-hl') as HTMLElement
        if (!el) return
        const rect = el.getBoundingClientRect()
        const wrect = wrap.getBoundingClientRect()
        wrap.scrollTop += rect.top - wrect.top - 90
      })
    },
    fmtPars(t: string): string[] {
      if (!t) return []
      return t.replace(/\r/g, '')
        .split(/\n\s*\n/)
        .map((block: string) => block.split('\n').map((s: string) => s.replace(/\s+/g, ' ').trim()).filter(Boolean).join(' '))
        .filter(Boolean)
    },
    cleanMd(t: string): string {
      if (!t) return ''
      return t.replace(/\r/g, '')
        .replace(/^[ \t]*(?:-{3,}|\*{3,}|_{3,})[ \t]*$/gm, '')
        .replace(/^[ \t]*#{1,6}[ \t]*/gm, '')
        .replace(/\*\*/g, '')
        .replace(/`{1,3}/g, '')
        .replace(/[∗*†‡§]/g, '')
        .replace(/^[ \t]*[-+•][ \t]+/gm, '')
        .replace(/[ \t]+\n/g, '\n')
        .replace(/\n{3,}/g, '\n\n')
    },
    _syncCol(src: HTMLElement, side: string) {
      if (!this.syncScroll || this.syncing) return
      const dstEl = this.$refs[side === 'en' ? 'zhCol' : 'enCol'] as HTMLElement
      if (!dstEl) return
      const srcRatio = src.scrollTop / Math.max(1, src.scrollHeight - src.clientHeight)
      this.syncing = true
      dstEl.scrollTop = srcRatio * Math.max(0, dstEl.scrollHeight - dstEl.clientHeight)
      requestAnimationFrame(() => { this.syncing = false })
    },
    onEnScroll(e: any) { this._syncCol(e.target as HTMLElement, 'en') },
    onZhScroll(e: any) { this._syncCol(e.target as HTMLElement, 'zh') },
  },
})
</script>
