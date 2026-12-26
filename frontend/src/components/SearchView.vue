<template>
  <section class="panel">
    <div class="panel-head"><h2><span class="m-ico" style="background:linear-gradient(135deg,#e0f7f4,#c2f2ea)">🔍</span> 模块四 · 论文检索、追踪与推荐</h2></div>

    <!-- 小部件：示例检索词 -->
    <div class="widget">
      <div class="widget-title">🎯 热门检索词</div>
      <div class="chip-row">
        <button v-for="s in searchPresets" :key="s" class="chip" @click="searchQuery=s; doSearch()">{{ s }}</button>
      </div>
    </div>

    <div class="qa-input">
      <input v-model="searchQuery" class="txt" placeholder="输入论文名/关键词，如 Transformer attention 或参考文献条目" @keyup.enter="doSearch" />
      <button class="btn primary" :disabled="!searchQuery || searchLoading" @click="doSearch">{{ searchLoading ? "检索中…" : "检索 arXiv" }}</button>
    </div>
    <!-- 小部件：结果画像 -->
    <div class="search-stat" v-if="searchResults.length">
      <div class="ss-item"><b>{{ searchResults.length }}</b> 检索结果</div>
      <div class="ss-item"><b>{{ searchResults.filter((it:any)=>it.reproducible).length }}</b> 附开源代码</div>
      <div class="ss-item"><b>{{ searchResults.length - searchResults.filter((it:any)=>it.reproducible).length }}</b> 无代码</div>
      <div class="ss-bar" title="可复现论文占比"><span :style="{ width: (searchResults.filter((it:any)=>it.reproducible).length / searchResults.length * 100) + '%' }"></span></div>
    </div>
    <div class="ingest-result" v-if="ingestMsg">{{ ingestMsg }}</div>
    <div class="cards">
      <div v-for="(it,i) in searchResults" :key="i" class="paper-card">
        <div class="pc-title">{{ it.title }}</div>
        <div class="pc-meta">{{ (it.authors||[]).slice(0,3).join(', ') }} · {{ (it.published||'').slice(0,10) }}</div>
        <p class="abs">{{ (it.abstract||'').slice(0,220) }}…</p>
        <div v-if="it.github_meta" class="repo-line">
          🔧 <a :href="it.github_meta.url" target="_blank" rel="noopener">{{ it.github_meta.repo }}</a>
          · ★{{ it.github_meta.stars }} · {{ it.github_meta.language || '—' }}
          <span v-if="it.github_meta.license"> · {{ it.github_meta.license }}</span>
          <span v-if="it.github_meta.archived" class="repo-warn"> · 已归档</span>
        </div>
        <div class="row">
          <span class="badge" :class="it.reproducible ? 'ocr' : ''">{{ it.reproducible ? "🔧 附开源代码·易复现" : "未校验到代码" }}</span>
          <a :href="pdfHref(it)" target="_blank" class="btn small">PDF</a>
          <a :href="it.url" target="_blank" class="btn small">详情</a>
          <button class="btn small" :disabled="ingestBusy" @click="downloadItem(it)">下载入库</button>
        </div>
        <div class="reason">推荐理由：{{ it.reason }}<span v-if="it.repro_reason"> ｜ {{ it.repro_reason }}</span></div>
      </div>
    </div>
    <div class="empty" v-if="searchError" style="color:#c0392b">{{ searchError }}</div>
    <div class="empty" v-else-if="searchLoading">正在向 arXiv 请求，首次约需 10–40 秒（arXiv 服务器响应较慢）…</div>
    <div class="empty" v-else-if="!searchResults.length">输入关键词检索 arXiv 最新论文</div>

    <!-- 小部件：arXiv 领域追踪 -->
    <div class="widget track-box">
      <div class="widget-title">📡 arXiv 领域追踪 <span class="widget-sub">后台定时刷新追踪主题，新论文进入收件箱</span></div>
      <div class="ingest-row">
        <input v-model="newTopicName" class="txt" placeholder="主题名（可选）" />
        <input v-model="newTopicQuery" class="txt" placeholder="追踪关键词，例如：retrieval augmented generation" @keyup.enter="addTopic" />
        <button class="btn primary" :disabled="!newTopicQuery || trackLoading" @click="addTopic">添加追踪</button>
        <button class="btn" :disabled="trackLoading" @click="refreshTracking">{{ trackLoading ? '刷新中…' : '立即刷新' }}</button>
      </div>
      <div class="topic-list" v-if="topics.length">
        <span v-for="(t, i) in topics" :key="i" class="pill topic-pill">
          {{ t.name }} <button class="topic-x" title="移除" @click="removeTopic(i)">×</button>
        </span>
      </div>
      <div class="ingest-result" v-if="trackMsg">{{ trackMsg }}</div>
      <div v-if="feed.length" class="track-feed">
        <div v-for="(f, i) in feed.slice(0, 12)" :key="i" class="track-item">
          <a :href="f.url" target="_blank" rel="noopener">{{ f.title }}</a>
          <span class="track-meta">{{ String(f.published || '').slice(0,10) }} · {{ f.topic || '' }}</span>
        </div>
      </div>
      <div v-else class="empty small-empty">暂无追踪记录：添加主题后点「立即刷新」，或等待后台定时任务</div>
    </div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api, arxivIdFromUrl } from '../api'
import { loadPapers } from '../store'

export default defineComponent({
  name: 'SearchView',
  data() {
    return {
      searchQuery: '', searchResults: [] as any[], searchLoading: false, searchError: '',
      searchPresets: ['Transformer', 'Large Language Model', 'Retrieval Augmented Generation'],
      ingestBusy: false, ingestMsg: '',
      topics: [] as any[], feed: [] as any[],
      trackLoading: false, trackMsg: '', newTopicName: '', newTopicQuery: '',
    }
  },
  methods: {
    async doSearch() {
      const q = (this.searchQuery || '').trim()
      if (!q || this.searchLoading) return
      this.searchLoading = true; this.searchError = ''
      try {
        const r = await api('/search/arxiv?q=' + encodeURIComponent(q) + '&max_results=8')
        if (r && r.ok === false) {
          this.searchResults = []
          this.searchError = '检索失败：' + (r.msg || 'arXiv 接口无响应')
        } else if (r && Array.isArray(r.items)) {
          this.searchResults = r.items
        } else {
          this.searchResults = []
          this.searchError = '检索失败：返回数据格式异常'
        }
      } catch (e: any) {
        this.searchResults = []
        this.searchError = '网络异常：' + (e && e.message ? e.message : e)
      } finally {
        this.searchLoading = false
      }
    },
    pdfHref(it: any) {
      const m = String((it && it.url) || '').match(/\/abs\/([^/?#]+)/)
      const id = m ? m[1] : ''
      return id ? '/api/arxiv/pdf?id=' + encodeURIComponent(id) : (it.pdf || '')
    },
    async downloadItem(it: any) {
      if (this.ingestBusy) return
      this.ingestBusy = true
      this.ingestMsg = '正在下载并提交解析…'
      try {
        const id = arxivIdFromUrl(it.url || '')
        const body = id ? { query: id, max_results: 1 } : { query: it.title, max_results: 1 }
        const r = await api('/ingest/arxiv', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
        })
        if (r && r.ok !== false) {
          const ing = (r.ingested || []).map((x: any) => x.arxiv_id || x.filename)
          const skip = (r.skipped || []).map((x: any) => x.arxiv_id)
          this.ingestMsg = (ing.length ? '已开始解析入库：' + ing.join('、') : '') +
            (skip.length ? ' 已在库中：' + skip.join('、') : '') || r.note || '已提交'
          if (ing.length) setTimeout(() => loadPapers(), 1200)
        } else {
          this.ingestMsg = '入库失败：' + ((r && r.msg) || '未知错误')
        }
      } catch (e) {
        this.ingestMsg = '入库请求失败：' + e
      }
      this.ingestBusy = false
    },
    // ---------- arXiv 领域追踪 ----------
    async loadTracking() {
      try {
        const r = await api('/tracking/topics')
        if (r && r.ok !== false) {
          this.topics = r.topics || []
          this.feed = r.feed || []
        }
      } catch { /* 忽略 */ }
    },
    async addTopic() {
      if (!this.newTopicQuery.trim() || this.trackLoading) return
      this.trackLoading = true
      try {
        const r = await api('/tracking/topics', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: this.newTopicName, query: this.newTopicQuery }),
        })
        if (r && r.ok) {
          this.topics = r.topics || []
          this.newTopicName = ''; this.newTopicQuery = ''
          this.trackMsg = '已添加追踪主题'
        } else {
          this.trackMsg = (r && r.msg) || '添加失败'
        }
      } catch (e) { this.trackMsg = '添加失败：' + e }
      this.trackLoading = false
    },
    async removeTopic(i: number) {
      try {
        const r = await api('/tracking/topics/' + i, { method: 'DELETE' })
        if (r && r.ok) this.topics = r.topics || []
        else this.trackMsg = (r && r.msg) || '移除失败'
      } catch (e) { this.trackMsg = '移除失败：' + e }
    },
    async refreshTracking() {
      if (this.trackLoading) return
      this.trackLoading = true; this.trackMsg = '正在刷新 arXiv 追踪…'
      try {
        const r = await api('/tracking/refresh?max_results=5', { method: 'POST' })
        if (r && r.ok) {
          this.feed = r.feed || []
          const errs = r.errors || []
          this.trackMsg = '刷新完成：新增 ' + ((r.new_items || []).length) + ' 篇' +
            (errs.length ? '，' + errs.length + ' 个主题失败' : '')
        } else {
          this.trackMsg = (r && r.msg) || '刷新失败'
        }
      } catch (e) { this.trackMsg = '刷新失败：' + e }
      this.trackLoading = false
    },
  },
  mounted() { this.loadTracking() },
})
</script>
