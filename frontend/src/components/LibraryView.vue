<template>
  <section class="panel">
    <div class="panel-head">
      <h2><span class="m-ico" style="background:linear-gradient(135deg,#fff7e0,#ffe9b0)">📁</span> 模块一 · PDF 管理与细粒度解析</h2>
      <div class="head-right">
        <span class="info">已入库 {{ papers.length }} 篇</span>
        <button class="btn primary" :disabled="uploading" @click="triggerUpload">上传 PDF（可多选）</button>
        <input type="file" ref="fileInput" accept=".pdf" multiple hidden @change="uploadFiles" />
      </div>
    </div>

    <!-- 小部件：统计概览 -->
    <div class="mini-stats">
      <div class="mini-stat"><div class="ms-num">{{ papers.length }}</div><div class="ms-label">论文总数</div></div>
      <div class="mini-stat"><div class="ms-num">{{ totalPages }}</div><div class="ms-label">总页数</div></div>
      <div class="mini-stat"><div class="ms-num">{{ ocrCount }}</div><div class="ms-label">OCR 扫描件</div></div>
      <div class="mini-stat"><div class="ms-num">{{ dedupCount }}</div><div class="ms-label">去重提醒</div></div>
    </div>

    <div class="notice" v-if="dedupNotice">{{ dedupNotice }}</div>
    <div class="dedup-box" v-if="dedupMeta">
      <div class="dedup-diff" v-if="dedupDiff && dedupDiff.stats">
        <b>版本差异摘要：</b>正文相似度 {{ dedupDiff.stats.body_similarity }} · 段落 +{{ dedupDiff.stats.added }} / -{{ dedupDiff.stats.removed }} / ~{{ dedupDiff.stats.modified }} · 参考文献 {{ dedupDiff.stats.refs_before }} → {{ dedupDiff.stats.refs_after }}
        <div class="dedup-abs" v-if="(dedupDiff.abstract_changes||[]).length">
          摘要变更：{{ clip(dedupDiff.abstract_changes[0].before, 60) }} → {{ clip(dedupDiff.abstract_changes[0].after, 60) }}
        </div>
      </div>
      <div class="dedup-diff" v-else>正在计算版本差异…</div>
      <div class="dedup-actions">
        <button class="btn small" @click="decideVersion('keep')">保留当前版</button>
        <button class="btn small" @click="decideVersion('overwrite')">覆盖当前版（用库中版）</button>
        <button class="btn small" @click="decideVersion('keep_both')">都保留</button>
      </div>
    </div>

    <!-- 自动检索入库（模块四闭环） -->
    <div class="widget ingest-box">
      <div class="widget-title">📥 自动检索入库 <span class="widget-sub">给定论文名 / arXiv 编号 / 参考文献列表，自动下载解析入库</span></div>
      <div class="ingest-row">
        <input v-model="ingestQuery" class="txt" placeholder="论文名称 / arXiv 编号 / 含 arXiv 编号的文本" @keyup.enter="ingestByQuery" />
        <button class="btn primary" :disabled="ingestBusy || !ingestQuery" @click="ingestByQuery">{{ ingestBusy ? '处理中…' : '检索并入库' }}</button>
      </div>
      <div class="ingest-row">
        <textarea v-model="ingestRefs" class="txt" rows="2" placeholder="参考文献列表（每行一条，含 arXiv 编号最佳；也可直接粘贴论文 References）"></textarea>
        <button class="btn" :disabled="ingestBusy || !ingestRefs" @click="ingestByRefs">按参考文献入库</button>
      </div>
      <div v-if="ingestResult" class="ingest-result">{{ ingestResult }}</div>
    </div>

    <div class="drop-tip" @dragover.prevent @drop.prevent="onDrop">📂 拖拽 PDF 到此处，或点击右上角上传（支持批量、自动 OCR / 去重）</div>

    <!-- 小部件：上传解析进度条 -->
    <div class="upload-progress" v-if="uploadTasks.length">
      <div class="up-title">⏳ 解析进度</div>
      <div v-for="t in uploadTasks" :key="t.pid" class="up-item">
        <span class="up-name">{{ t.name }}</span>
        <span class="up-track"><span class="up-fill" :class="'st'+t.status" :style="{ width: (t.progress||0) + '%' }"></span></span>
        <span class="up-pct">{{ t.progress || 0 }}%</span>
        <span class="up-st" :class="t.status">{{ t.status==='done' ? '✔ 完成' : (t.status==='error' ? '✘ 失败' : (t.stage || '解析中…')) }}</span>
      </div>
    </div>

    <!-- 小部件：使用流程指引 -->
    <div class="lib-steps">
      <div class="lst-item"><span class="lst-n">1</span>上传 PDF</div>
      <div class="lst-arrow">→</div>
      <div class="lst-item"><span class="lst-n">2</span>细粒度解析</div>
      <div class="lst-arrow">→</div>
      <div class="lst-item"><span class="lst-n">3</span>抗幻觉问答</div>
      <div class="lst-arrow">→</div>
      <div class="lst-item"><span class="lst-n">4</span>图谱 / 写作</div>
    </div>

    <div class="cards">
      <div v-for="p in papers" :key="p.id" class="paper-card">
        <div class="pc-head">
          <div class="pc-title">{{ p.title || p.filename }}</div>
          <button class="btn danger small" @click="delPaper(p.id)">删除</button>
        </div>
        <div class="pc-meta">
          <span>{{ p.filename }}</span><span>{{ p.page_count }} 页</span>
          <span v-if="isOcr(p)" class="badge ocr">OCR</span><span v-else class="badge">矢量</span>
        </div>
        <div class="pc-actions">
          <button class="btn small" @click="showParse(p.id)">细粒度解析</button>
          <button class="btn small" @click="askThis(p.id, p.title)">就本文提问</button>
          <button class="btn small" @click="reparse(p.id)">重新解析(OCR)</button>
          <button class="btn small" @click="ingestReferences(p.id)" :disabled="ingestBusy">从参考文献入库</button>
        </div>
      </div>
    </div>
    <div class="empty" v-if="!papers.length">尚未上传论文，请上传 PDF（官方测试集：1706.03762 等）</div>

    <div class="parse-box" v-if="parse">
      <div class="parse-head"><h3>细粒度解析结果</h3><button class="btn small" @click="parse = null">关闭</button></div>
      <div class="pmeta">
        <div><b>标题：</b>{{ parse.meta.title }}</div>
        <div>
          <b>作者/机构：</b>{{ parse.meta.authors || "—" }}
          <div v-if="(parse.meta.authors_list||[]).length" class="author-list">
            <span v-for="(a,i) in parse.meta.authors_list.slice(0,8)" :key="i" class="author-item">
              {{ a.name }}<em v-if="a.affiliation"> · {{ a.affiliation }}</em>
            </span>
          </div>
        </div>
        <div><b>摘要：</b>{{ parse.meta.abstract || "—" }}</div>
      </div>
      <div class="ptabs">
        <button v-for="pt in parseTabs" :key="pt" class="btn small" :class="{active: parseTab===pt}" @click="parseTab=pt">{{ pt }}</button>
      </div>
      <div v-if="parseTab==='标题树'">
        <ul class="tree">
          <li v-for="(h,i) in parse.headings.slice(0,50)" :key="i" :class="'lv'+h.level"><span class="lv-tag">{{ 'H'+h.level }}</span> {{ h.title }} <em>p{{ h.page }}</em></li>
        </ul>
      </div>
      <div v-if="parseTab==='公式'">
        <div v-if="(parse.formulas||[]).length" class="f-list">
          <div v-for="(f,i) in parse.formulas.slice(0,20)" :key="i" class="f-row">
            <span class="f-pg">p{{ (parse.formula_pages||[])[i] || '-' }}</span>
            <div class="formula f-body math-block" v-html="renderFormula(f)"></div>
          </div>
        </div>
        <pre class="formula" v-else>无</pre>
      </div>
      <div v-if="parseTab==='表格'">
        <div v-for="(t,i) in parse.tables.slice(0,5)" :key="i"><div class="tbl-caption">p{{ t.page }}</div><table class="tbl"><tr v-for="(row,ri) in t.data" :key="ri"><td v-for="(c,ci) in row" :key="ci">{{ c }}</td></tr></table></div>
      </div>
      <div v-if="parseTab==='图表'">
        <div v-if="(parse.figures||[]).length || (parse.table_captions||[]).length">
          <div v-for="(f,i) in (parse.figures||[]).slice(0,20)" :key="'f'+i" class="fig-row">
            <span class="fig-tag">图</span> <b>{{ f.caption || f.text || 'Figure' }}</b> <em>p{{ f.page }}</em>
          </div>
          <div v-for="(t,i) in (parse.table_captions||[]).slice(0,20)" :key="'t'+i" class="fig-row">
            <span class="fig-tag tbl">表</span> <b>{{ t.caption || t.text || 'Table' }}</b> <em>p{{ t.page }}</em>
          </div>
        </div>
        <div v-else class="hr-loading-body">未抽取到图表题注</div>
        <div v-if="(parse.images||[]).length" class="fig-thumbs">
          <div v-for="(im,i) in parse.images.slice(0,12)" :key="'im'+i" class="fig-thumb">
            <img :src="'/api/papers/' + parsePid + '/figure/' + i" :alt="'第' + im.page + '页图像'" loading="lazy" />
            <span>p{{ im.page }} · {{ Math.round(im.width) }}×{{ Math.round(im.height) }}</span>
          </div>
        </div>
      </div>
      <div v-if="parseTab==='参考文献'"><ol class="refs"><li v-for="r in parse.references.slice(0,20)" :key="r.idx">[{{r.idx}}] {{ r.text }}</li></ol></div>
    </div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api, clip, isOcr } from '../api'
import { askInQa, appStore, loadPapers } from '../store'
import { renderFormula } from '../markdown'

export default defineComponent({
  name: 'LibraryView',
  data() {
    return {
      uploading: false, uploadTasks: [] as any[],
      dedupNotice: '', dedupMeta: null as any, dedupDiff: null as any,
      parse: null as any, parsePid: '', parseTab: '标题树',
      parseTabs: ['标题树', '公式', '表格', '图表', '参考文献'],
      ingestQuery: '', ingestRefs: '', ingestBusy: false, ingestResult: '',
    }
  },
  computed: {
    papers(): any[] { return appStore.papers },
    totalPages(): number { return this.papers.reduce((s: number, p: any) => s + (p.page_count || 0), 0) },
    ocrCount(): number { return this.papers.filter((p: any) => isOcr(p)).length },
    dedupCount(): number { return this.dedupNotice ? 1 : 0 },
  },
  methods: {
    renderFormula,
    clip, isOcr,
    async loadPapers() { await loadPapers() },
    triggerUpload() { (this.$refs.fileInput as HTMLInputElement).click() },
    async onDrop(e: any) {
      const files = Array.from(e.dataTransfer.files || []).filter((f: any) => f.name.toLowerCase().endsWith('.pdf'))
      if (!files.length) return
      await this.startUpload(files)
    },
    async uploadFiles(e: any) {
      const files = Array.from(e.target.files || [])
      if (!files.length) return
      await this.startUpload(files)
      e.target.value = ''
    },
    async startUpload(files: any[]) {
      this.uploading = true; this.dedupNotice = ''; this.dedupMeta = null; this.dedupDiff = null
      const fd = new FormData()
      files.forEach((f: any) => fd.append('files', f))
      const r = await api('/upload', { method: 'POST', body: fd })
      const results = r.results || []
      for (const f of files) {
        const res = results.find((x: any) => x.filename === f.name)
        if (res && res.ok) this.uploadTasks.push({ name: f.name, pid: res.id, progress: 0, status: 'parsing', stage: '' })
      }
      await this.pollUploads()
    },
    async reparse(id: string) {
      if (!confirm('将重新解析该论文（OCR 全页重扫，可能需要数十秒），继续？')) return
      const p = this.papers.find((x: any) => x.id === id)
      const r = await api('/papers/' + id + '/reparse', { method: 'POST' })
      if (!r.ok) return alert(r.msg || '重新解析失败')
      this.uploadTasks.push({ name: (p && p.title) || '重新解析', pid: id, progress: 0, status: 'parsing', stage: '' })
      await this.pollUploads()
    },
    async pollUploads() {
      const pending = () => this.uploadTasks.some((t: any) => t.status === 'parsing')
      while (pending()) {
        const active = this.uploadTasks.filter((t: any) => t.status === 'parsing')
        for (const t of active) {
          try {
            const st = await api('/parse/' + t.pid + '/status')
            t.progress = st.progress || 0
            t.stage = st.stage || ''
            if (st.status === 'done') { t.status = 'done'; t.progress = 100; t.dedup = st.dedup }
            else if (st.status === 'error') { t.status = 'error'; t.error = st.error || '' }
          } catch { /* 下一轮再试 */ }
        }
        if (pending()) await new Promise((res) => setTimeout(res, 700))
      }
      const dupTask = this.uploadTasks.find((t: any) => t.dedup && t.dedup.notice)
      if (dupTask) {
        this.dedupNotice = dupTask.dedup.notice
        this.dedupMeta = {
          pid: dupTask.pid,
          other: dupTask.dedup.similar_pid || '',
          similarTitle: dupTask.dedup.similar_to || '',
        }
        await this.loadDedupDiff()
      }
      this.uploading = false
      await loadPapers()
    },
    async loadDedupDiff() {
      const m = this.dedupMeta
      if (!m || !m.pid || !m.other) { this.dedupDiff = null; return }
      try {
        const d = await api('/papers/' + m.pid + '/diff/' + m.other)
        this.dedupDiff = d && d.ok !== false ? d : null
      } catch { this.dedupDiff = null }
    },
    async decideVersion(action: string) {
      const m = this.dedupMeta
      if (!m || !m.pid) return
      const r = await api('/papers/' + m.pid + '/version', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, other_id: m.other || '' }),
      })
      if (r && r.ok) {
        this.dedupNotice = action === 'keep' ? '已保留当前版本' : (action === 'overwrite' ? '已用库中版本覆盖当前上传' : '已保留两个版本')
        this.dedupMeta = null; this.dedupDiff = null
        await loadPapers()
      }
    },
    async delPaper(id: string) {
      if (!confirm('确认删除该论文？')) return
      await api('/papers/' + id, { method: 'DELETE' })
      await loadPapers()
    },
    async showParse(id: string) {
      this.parsePid = id; this.parseTab = '标题树'
      const r = await api('/papers/' + id + '/parse')
      this.parse = r.ok ? r : null
    },
    askThis(id: string, title: string) {
      askInQa('请解析这篇论文' + (title ? '《' + title + '》' : '') + '的核心贡献与创新点', [id])
    },
    // ---------- 自动入库（论文名 / 参考文献） ----------
    _ingestSummary(r: any): string {
      if (!r || r.ok === false) return (r && r.msg) || '入库失败'
      const ing = (r.ingested || []).map((x: any) => x.arxiv_id || x.filename)
      const skip = (r.skipped || []).map((x: any) => x.arxiv_id)
      const fail = (r.failed || []).map((x: any) => `${x.arxiv_id}(${x.reason || '失败'})`)
      const parts: string[] = []
      if (ing.length) parts.push('已开始解析入库：' + ing.join('、'))
      if (skip.length) parts.push('已在库中跳过：' + skip.join('、'))
      if (fail.length) parts.push('失败：' + fail.join('；'))
      return parts.join(' ｜ ') || r.note || '没有新增论文'
    },
    async _runIngest(body: any) {
      this.ingestBusy = true; this.ingestResult = '正在检索并下载…'
      try {
        const r = await api('/ingest/arxiv', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
        })
        this.ingestResult = this._ingestSummary(r)
        if ((r.ingested || []).length) setTimeout(() => loadPapers(), 1200)
      } catch (e) {
        this.ingestResult = '入库请求失败：' + e
      }
      this.ingestBusy = false
    },
    async ingestByQuery() {
      if (!this.ingestQuery.trim() || this.ingestBusy) return
      await this._runIngest({ query: this.ingestQuery, max_results: 3 })
    },
    async ingestByRefs() {
      if (!this.ingestRefs.trim() || this.ingestBusy) return
      const refs = this.ingestRefs.split(/\n+/).map((s) => s.trim()).filter(Boolean)
      await this._runIngest({ references: refs, max_results: 3 })
    },
    async ingestReferences(pid: string) {
      if (this.ingestBusy) return
      await this._runIngest({ paper_id: pid, max_results: 3 })
    },
  },
})
</script>
