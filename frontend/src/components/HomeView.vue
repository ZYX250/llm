<template>
  <section class="panel home-panel">
    <div class="panel-banner">
      <div>
        <h1 class="banner-title">科研助手 Agent 系统</h1>
        <p class="banner-sub">PDF 细粒度解析 · 抗幻觉 RAG 问答 · 引用图谱挖掘 · 学术写作 Copilot</p>
      </div>
      <div class="banner-pills">
        <span class="pill">📁 已入库 {{ papers.length }} 篇</span>
        <span class="pill">🔗 图谱节点 {{ graphCount }}</span>
        <span class="pill">✨ Agent 已就绪</span>
      </div>
    </div>

    <div class="cards-row">
      <div v-for="c in capCards" :key="c.key" class="cap-card" @click="go(c.key)">
        <div class="cap-ico">{{ c.ico }}</div>
        <div>
          <div class="cap-title">{{ c.title }}</div>
          <div class="cap-sub">{{ c.sub }}</div>
        </div>
      </div>
    </div>

    <div class="section-label">快捷操作 · 点一下直接出结果
      <select v-if="papers.length" class="paper-picker" v-model="homeSelectedPid">
        <option value="">全部已入库论文</option>
        <option v-for="p in papers" :key="p.id" :value="p.id">{{ p.title }}</option>
      </select>
    </div>
    <div class="func-row">
      <button v-for="f in funcBtns" :key="f.key" class="func-btn" :class="{active: homeAction===f.key}" @click="runAction(f.key)">
        <span class="fb-ico">{{ f.ico }}</span>{{ f.name }}
      </button>
    </div>
    <div class="home-result" v-if="homeResult">
      <div class="hr-head">{{ homeActionTitle }} <span v-if="homeBusy" class="hr-loading">生成中…</span></div>
      <div class="hr-body" v-if="!homeBusy" v-html="homeResult"></div>
      <div class="hr-body hr-loading-body" v-else>正在调用大模型，请稍候…</div>
    </div>

    <div class="chat-card">
      <div class="chat-head">
        <div>
          <div class="chat-title">✨ 科研助手 Agent 已启动</div>
          <div class="chat-sub">我是科研助手，负责论文解析、知识问答、引用图谱与写作辅助。试试输入：帮我解析这篇论文 / 生成引用图谱 / 写一篇综述…</div>
        </div>
        <span class="chat-time">{{ nowTime }}</span>
      </div>

      <div class="chat-presets" v-if="!agentMsgs.length">
        <span class="cp-label">试试：</span>
        <button v-for="q in homePresets" :key="q" class="cp-btn" @click="agentInput = q">{{ q }}</button>
      </div>

      <div class="chat-body" ref="chatBody">
        <div class="msg" :class="m.role" v-for="(m, i) in agentMsgs" :key="i">
          <div v-if="m.role === 'assistant' && m.plan && m.plan.steps && m.plan.steps.length" class="plan-box">
            <span class="plan-title">🧭 计划</span>
            <span v-for="(s, si) in m.plan.steps" :key="si" class="plan-step">{{ Number(si) + 1 }}. {{ s.tool }}</span>
          </div>
          <div v-if="m.role === 'assistant' && m.steps && m.steps.length" class="agent-steps">
            <span v-for="(s, si) in m.steps" :key="si" class="astp">
              <span class="astp-n">{{ Number(si) + 1 }}</span>{{ s.action }}
              <span v-if="Number(si) < m.steps.length - 1" class="astp-arrow">→</span>
            </span>
          </div>
          <div class="bubble">
            <span v-if="m.role === 'assistant' && m.toolLabel" class="tool-tag">{{ m.toolLabel }}</span>
            {{ m.text }}
          </div>
          <div v-if="m.role === 'assistant' && m.roles && m.roles.length" class="agent-roles">🤖 {{ m.roles.join(" → ") }}</div>
          <div v-if="m.role === 'assistant' && m.critic" class="agent-critic">
            🤖 Critic 校验
            <span class="conf" :class="m.critic.status==='fail' ? 'c低' : (m.critic.status==='warn' ? 'c中' : 'c高')">
              {{ m.critic.status==='fail' ? '未通过' : (m.critic.status==='warn' ? '存疑' : '通过') }}
            </span>
            <span v-if="m.critic.revision_rounds"> · 已自动重答</span>
            <span v-if="m.critic.issues && m.critic.issues.length"> · {{ m.critic.issues[0].detail }}</span>
          </div>
          <button v-if="m.role === 'assistant' && m.jump" class="jump-btn" @click="go(m.jump)">前往使用 →</button>
        </div>
      </div>

      <div class="chat-input">
        <input v-model="agentInput" placeholder="输入需求，例如：帮我解析上传的论文 / 生成引用图谱 / 写一篇综述" @keyup.enter="agentSend" />
        <button class="btn primary" :disabled="!agentInput || agentBusy" @click="agentSend">{{ agentBusy ? "思考中…" : "发送" }}</button>
        <button v-if="agentBusy" class="btn small" @click="cancelAgent">⏹ 取消</button>
      </div>
    </div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api, readSSE } from '../api'
import { appStore, go, loadPapers } from '../store'

export default defineComponent({
  name: 'HomeView',
  data() {
    return {
      nowTime: '',
      homeAction: '', homeResult: '', homeBusy: false, homeActionTitle: '', homeSelectedPid: '',
      graphCount: 0,
      homePresets: ['帮我解析这篇论文', '生成引用图谱', '写一篇综述', '对比 BERT 与 Transformer'],
      agentMsgs: [] as any[], agentInput: '', agentBusy: false, agentSession: '', agentAbort: null as any,
      capCards: [
        { key: 'library', ico: '📁', title: '文献库', sub: '上传 · OCR · 去重' },
        { key: 'qa', ico: '💬', title: '智能问答', sub: 'RAG 溯源锚点' },
        { key: 'read', ico: '📖', title: '双语阅读', sub: '中英对照翻译' },
        { key: 'search', ico: '🔍', title: '论文检索', sub: 'arXiv 文献追踪' },
        { key: 'graph', ico: '🕸', title: '引用图谱', sub: '基石 · 综述' },
        { key: 'write', ico: '✍️', title: '写作 Copilot', sub: '框架 · 可视化' },
      ],
      funcBtns: [
        { key: 'summary', name: '一句话总结', ico: '📖' },
        { key: 'roadmap', name: '研究路线图', ico: '💡' },
        { key: 'review', name: '自动写综述', ico: '📝' },
        { key: 'trans', name: '翻译标题', ico: '🌐' },
        { key: 'arxiv', name: 'arXiv最新', ico: '🔍' },
        { key: 'graph', name: '引用图谱', ico: '🕸' },
        { key: 'diff', name: '版本对比', ico: '🔄' },
        { key: 'ideas', name: '未来方向', ico: '🧭' },
      ],
      toolToView: {
        rag_qa: 'qa', dedup: 'library', read_translate: 'read',
        arxiv_search: 'search', graph_review: 'graph', writing_copilot: 'write',
        ingest_papers: 'library', validate_ideas: 'insight',
      },
      timer: 0 as any,
    }
  },
  computed: {
    papers(): any[] { return appStore.papers },
  },
  methods: {
    go(view: string) { go(view) },
    async api(url: string, opts?: any) { return api(url, opts) },
    esc(t: any) {
      return String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    },
    clip(t: any, n: number) {
      const s = String(t == null ? '' : t)
      return s.length > n ? s.slice(0, n) + '…' : s
    },
    async runAction(key: string) {
      if (this.homeBusy) return
      this.homeAction = key; this.homeResult = '…'; this.homeBusy = true
      const titles: Record<string, string> = {
        summary: '📖 一句话总结', roadmap: '💡 研究路线图', review: '📝 自动写综述',
        trans: '🌐 标题翻译', arxiv: '🔍 arXiv 最新相关论文', graph: '🕸 引用图谱概览',
        diff: '🔄 版本对比', ideas: '🧭 未来方向',
      }
      this.homeActionTitle = titles[key] || ''
      const pidList = this.homeSelectedPid ? [this.homeSelectedPid] : this.papers.map((p: any) => p.id)
      const esc = this.esc
      try {
        if (key === 'summary') {
          const r = await api('/qa', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query: '用一句话总结这篇论文的核心贡献和方法', paper_ids: pidList, top_k: 4 }) })
          this.homeResult = (r.answer || '').replace(/\n/g, '<br/>')
        } else if (key === 'roadmap') {
          const r = await api('/research/roadmap', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scope: pidList }) })
          this.homeResult = (r.roadmap || r.msg || '出错').replace(/\n/g, '<br/>')
        } else if (key === 'review') {
          const r = await api('/graph/summary', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scope: pidList }) })
          this.homeResult = '<b>综述：</b><br/>' + (r.summary || '') + '<br/><br/><b>未来方向：</b><br/>' + (r.future || '').replace(/\n/g, '<br/>')
        } else if (key === 'trans') {
          const p = this.papers.find((x: any) => x.id === this.homeSelectedPid) || this.papers[0]
          const t = p ? p.title : 'Layer Normalization'
          const r = await api('/translate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: t }) })
          this.homeResult = '原文：' + t + '<br/>译文：' + (r.translated || '')
        } else if (key === 'arxiv') {
          const p = this.papers.find((x: any) => x.id === this.homeSelectedPid) || this.papers[0]
          const kw = p ? p.title.split(' ').slice(0, 3).join(' ') : 'layer normalization'
          const r = await api('/search/arxiv?q=' + encodeURIComponent(kw) + '&max_results=5')
          this.homeResult = (r.items || []).map((it: any, i: number) => `<b>${i + 1}. ${esc(it.title)}</b><br/><span style="color:#888">${esc(String(it.abstract || '').slice(0, 120))}…</span><br/><br/>`).join('') || '暂无结果'
        } else if (key === 'graph') {
          const r = await api('/graph')
          if (r.empty) this.homeResult = '还没入库论文，先去文献库上传 PDF～'
          else this.homeResult = `节点：<b>${r.nodes.length}</b> 个论文<br/>引用关系：<b>${r.links.length}</b> 条边<br/>基石论文：<b>${(r.cornerstone || []).map((n: any) => n.title).slice(0, 3).join('、') || '无'}</b>`
        } else if (key === 'diff') {
          const ids = this.papers.map((p: any) => p.id)
          if (ids.length < 2) {
            this.homeResult = '至少需要两篇论文（如 v1 与 v7）才能对比版本差异'
          } else {
            const r = await api('/papers/' + ids[0] + '/diff/' + ids[1])
            const st = r.stats || {}
            const lines = [`<b>正文相似度 ${st.body_similarity ?? '-'}</b> · 新增 ${st.added} · 删除 ${st.removed} · 修改 ${st.modified} · 参考文献 ${st.refs_before}→${st.refs_after}`]
            ;(r.abstract_changes || []).slice(0, 4).forEach((c: any) => {
              lines.push(`<span style="color:#b02a37">[摘要·${c.type}]</span> ${esc(c.before || '')} → ${esc(c.after || '')}`)
            })
            ;(r.refs_added || []).slice(0, 3).forEach((x: any) => lines.push(`<span style="color:#1a7f37">+ 新增文献</span> ${esc(x.text || '')}`))
            this.homeResult = lines.join('<br/>')
          }
        } else if (key === 'ideas') {
          const pid = this.homeSelectedPid || (this.papers[0] && this.papers[0].id)
          if (!pid) {
            this.homeResult = '先上传论文'
          } else {
            const r = await api('/papers/' + pid + '/future-work')
            const ideas = r.ideas || []
            this.homeResult = ideas.length
              ? ideas.map((x: any, i: number) => `<b>${i + 1}. ${esc(x.text)}</b> <span style="color:#888">（${esc(x.category)} · ${esc(x.status)}）</span>`).join('<br/>')
              : '未抽取到未来方向（该论文结论里没有明确 future work 句）'
          }
        }
      } catch (e) {
        this.homeResult = '调用失败：' + e
      }
      this.homeBusy = false
    },
    toolLabel(t: string) {
      const map: Record<string, string> = {
        rag_qa: '知识问答', dedup: '文献去重', read_translate: '双语阅读',
        arxiv_search: '论文检索', graph_review: '引用图谱', writing_copilot: '写作Copilot',
        ingest_papers: '论文自动入库', validate_ideas: '旧 idea 校验', general: '通用',
      }
      return map[t] || ''
    },
    scrollChat() {
      this.$nextTick(() => {
        const el = this.$refs.chatBody as HTMLElement
        if (el) el.scrollTop = el.scrollHeight
      })
    },
    cancelAgent() {
      if (this.agentAbort) this.agentAbort.abort()
    },
    async agentSend() {
      const q = (this.agentInput || '').trim()
      if (!q || this.agentBusy) return
      this.agentMsgs.push({ role: 'user', text: q })
      this.agentInput = ''; this.agentBusy = true; this.scrollChat()
      this.agentMsgs.push({ role: 'assistant', text: '正在规划…', toolLabel: '', jump: '', steps: [], streaming: true, plan: null, critic: null, roles: [] })
      const idx = this.agentMsgs.length - 1
      const ctrl = new AbortController()
      this.agentAbort = ctrl
      try {
        await readSSE('/agent/chat/stream', { query: q, session_id: this.agentSession, plan: null }, (obj: any) => {
          if (obj.state) {
            const st = obj.state
            if (st.plan) this.agentMsgs[idx].plan = st.plan
            if (st.agent) {
              const roles = this.agentMsgs[idx].roles
              if (!roles.length || roles[roles.length - 1] !== st.agent) roles.push(st.agent)
            }
            this.scrollChat()
          }
          if (obj.token) {
            const m = this.agentMsgs[idx]
            if (m.text === '正在规划…') m.text = ''
            m.text += obj.token.delta || ''
            this.scrollChat()
          }
          if (obj.replace) {
            this.agentMsgs[idx].text = obj.replace.text || ''
            this.scrollChat()
          }
          if (obj.step) {
            this.agentMsgs[idx].steps.push({ action: obj.step.action, tool: obj.step.tool })
            this.scrollChat()
          }
          if (obj.done) {
            const r = obj.result || {}
            const tool = ((obj.steps || [])[0] || {}).tool || ''
            const m = this.agentMsgs[idx]
            m.text = r.answer || r.note || r.msg || '已理解你的需求，请前往对应模块使用。'
            m.toolLabel = this.toolLabel(tool); m.jump = tool ? (this.toolToView[tool] || '') : ''
            m.critic = r.critic || null
            if (r.planned_steps && r.planned_steps.length) m.plan = { steps: r.planned_steps }
            m.streaming = false
          }
        }, ctrl.signal)
        if (this.agentMsgs[idx].streaming) this.agentMsgs[idx].streaming = false
      } catch (e) {
        this.agentMsgs[idx].streaming = false
        this.agentMsgs[idx].text = ctrl.signal.aborted
          ? '（已取消本次回答）' + (this.agentMsgs[idx].text || '')
          : '服务暂不可用：' + e
      } finally {
        this.agentAbort = null
      }
      this.agentBusy = false; this.scrollChat()
    },
  },
  mounted() {
    this.agentSession = 's' + Date.now().toString(36)
    loadPapers()
    api('/graph').then((r: any) => { this.graphCount = (r.nodes || []).length }).catch(() => {})
    const tick = () => { this.nowTime = new Date().toTimeString().slice(0, 8) }
    tick(); this.timer = setInterval(tick, 1000)
  },
  beforeUnmount() { clearInterval(this.timer) },
})
</script>
