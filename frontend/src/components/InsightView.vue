<template>
  <section class="panel">
    <div class="panel-head">
      <h2><span class="m-ico" style="background:linear-gradient(135deg,#e8f7ff,#d6e8ff)">✨</span> 创新闭环 · 版本演进 → Future Work → 图谱定位</h2>
      <div class="head-right">
        <button class="btn small" @click="exportInsight">⬇ 导出报告</button>
        <button class="btn small" :disabled="validation.loading" @click="validateIdeas">{{ validation.loading ? '校验中…' : '🔎 校验旧 idea' }}</button>
        <button class="btn small" :disabled="insight.loading" @click="loadInsight">{{ insight.loading ? "生成中…" : "刷新" }}</button>
      </div>
    </div>
    <div v-if="insight.error" class="insight-error">⚠ {{ insight.error }}（点右上「刷新」重试）</div>
    <div class="insight-row">
      <div class="widget insight-card">
        <div class="widget-title">🔄 版本演进</div>
        <div v-if="insight.diff && insight.diff.stats">
          <p>正文相似度 <b>{{ insight.diff.stats.body_similarity }}</b> · 段落 +{{ insight.diff.stats.added }} / -{{ insight.diff.stats.removed }} / ~{{ insight.diff.stats.modified }}</p>
          <p>参考文献 {{ insight.diff.stats.refs_before }} → {{ insight.diff.stats.refs_after }}（+{{ insight.diff.stats.refs_added }} / -{{ insight.diff.stats.refs_removed }}）</p>
          <div v-for="(c,i) in (insight.diff.abstract_changes||[]).slice(0,2)" :key="i" class="insight-note">
            摘要：{{ clip(c.before, 130) }} <span class="insight-arrow">→</span> {{ clip(c.after, 130) }}
          </div>
        </div>
        <div v-else class="hr-loading-body">需要两篇同题论文（如 v1/v7）才能对比</div>
      </div>
      <div class="widget insight-card">
        <div class="widget-title">🧭 Future Work 面板</div>
        <p>共抽出 <b>{{ insight.ideas.length }}</b> 条原子 idea</p>
        <div class="chip-row">
          <span v-for="(v,k) in (insight.stats.by_category||{})" :key="k" class="pill">{{ k }} {{ v }}</span>
        </div>
        <div class="insight-sub">按类别分布 · 仍开放</div>
        <div v-for="(it,i) in (insight.ideas||[]).slice(0,4)" :key="'m'+i" class="idea-mini">
          <span class="idea-tag">{{ it.category }}</span><span class="idea-mini-text">{{ clip(it.text, 92) }}</span>
        </div>
      </div>
      <div class="widget insight-card">
        <div class="widget-title">🕸 图谱定位</div>
        <div v-if="insight.graph">
          <p>论文节点 <b>{{ (insight.graph.nodes||[]).length }}</b> · 关系边 <b>{{ (insight.graph.links||[]).length }}</b></p>
          <div class="insight-sub">基石论文（PageRank）</div>
          <div v-for="n in (insight.graph.cornerstone||[]).slice(0,3)" :key="'c'+n.id" class="idea-mini">
            <span class="idea-mini-text">🏛 {{ clip(n.title, 46) }}</span><em>PR {{ typeof n.pagerank === 'number' ? n.pagerank.toFixed(3) : (n.pagerank || '—') }}</em>
          </div>
          <div v-for="n in (insight.graph.derivative||[]).slice(0,3)" :key="'d'+n.id" class="idea-mini">
            <span class="idea-mini-text">🌱 衍生：{{ clip(n.title, 46) }}</span>
          </div>
        </div>
        <div v-else class="hr-loading-body">暂无图谱</div>
      </div>
    </div>

    <!-- 旧 idea 程序化校验（时间线 + 相似度） -->
    <div class="widget validate-box" v-if="validation.ideas.length">
      <div class="widget-title">🧪 旧 idea 程序化校验
        <span class="widget-sub">arXiv 后续论文时间线 + 语义相似度（非 LLM 主观判断）</span>
      </div>
      <div class="validate-stats">
        <span class="pill">校验 {{ validation.stats.n_validated || 0 }} 条</span>
        <span class="pill risk">可能已被解决 {{ validation.stats.n_solved || 0 }}</span>
        <span class="pill safe">仍开放 {{ validation.stats.n_open || 0 }}</span>
      </div>
      <div v-for="(it,i) in validation.ideas" :key="'v'+i" class="validate-row">
        <div class="validate-head">
          <span class="status-badge" :class="it.status === '可能已被解决' ? 'solved' : (it.status === '待人工确认' ? 'unknown' : 'open')">{{ it.status }}</span>
          <span class="idea-text">{{ it.text }}</span>
          <span class="validate-sim" v-if="it.max_similarity != null">相似度 {{ Number(it.max_similarity).toFixed(3) }} · {{ it.method }}</span>
        </div>
        <div class="validate-reason">{{ it.reason }}</div>
        <div v-if="(it.candidates||[]).length" class="validate-cands">
          <a v-for="(c,j) in (it.candidates||[]).slice(0,2)" :key="j" :href="c.url" target="_blank" rel="noopener">{{ c.title }}</a>
          <span class="cand-meta" v-if="it.candidates[0]">{{ String(it.candidates[0].published||'').slice(0,10) }}</span>
        </div>
      </div>
      <div v-if="validation.stats.n_solved" class="insight-note">
        ⚠ 上述「可能已被解决」的旧 idea 已在「仍开放」摘要中排除，导出报告时默认只保留仍开放项。
      </div>
    </div>
    <div v-else-if="validation.error" class="insight-error">⚠ {{ validation.error }}</div>

    <div class="widget" v-if="(insight.ideas||[]).length">
      <div class="widget-title">🧠 全部 Future Work 原子面板（{{ insight.ideas.length }}）</div>
      <div v-for="(it,i) in insight.ideas.slice(0,40)" :key="i" class="idea-wrap">
        <div class="idea-row">
          <span class="idea-tag">{{ it.category }}</span>
          <span class="idea-text">{{ it.text }}</span>
          <span class="idea-doc">{{ it.doc_title }}</span>
          <button class="idea-solve-btn" @click="solveIdea(it, i)">🔍 谁解决</button>
        </div>
        <div v-if="ideaSolve[i]" class="idea-solve-box">
          <span v-if="ideaSolve[i].loading">正在 arXiv 检索可能解决它的论文…</span>
          <span v-else-if="ideaSolve[i].error">{{ ideaSolve[i].error }}</span>
          <template v-else>
            <div v-for="(c,j) in ideaSolve[i].items" :key="j" class="idea-cand">
              <a :href="c.url" target="_blank" rel="noopener">{{ c.title }}</a>
              <em v-if="c.published"> · {{ String(c.published).slice(0, 10) }}</em>
              <span v-if="c.reproducible" class="idea-repro">含开源代码</span>
            </div>
            <div v-if="!ideaSolve[i].items.length">arXiv 暂未返回候选论文（可稍后重试）</div>
          </template>
        </div>
      </div>
    </div>
    <div class="insight-flow">版本 diff 量化「演进」 → Future Work 抽取「方向」 → 图谱定位「谁在影响谁」 → 程序化校验判定「谁解决了」</div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api } from '../api'
import { appStore } from '../store'

export default defineComponent({
  name: 'InsightView',
  data() {
    return {
      insight: { loading: false, diff: null, ideas: [] as any[], stats: {} as any, graph: null as any, error: '' },
      ideaSolve: {} as Record<string, any>,
      validation: { loading: false, ideas: [] as any[], open_ideas: [] as any[], stats: {} as any, error: '' },
    }
  },
  computed: {
    papers(): any[] { return appStore.papers },
  },
  methods: {
    clip(t: any, n: number) {
      const s = String(t == null ? '' : t)
      return s.length > n ? s.slice(0, n) + '…' : s
    },
    async loadInsight() {
      const ins: any = { loading: true, diff: null, ideas: [], stats: {}, graph: null, error: '' }
      this.insight = ins
      const timeout = (p: Promise<any>, ms: number) => Promise.race([
        p, new Promise((_, rej) => setTimeout(() => rej(new Error('请求超时')), ms)),
      ])
      try {
        const papers = this.papers || []
        const scope = papers.map((p: any) => p.id)
        let pair: string[] | null = null
        for (let i = 0; i < papers.length && !pair; i++) {
          for (let j = i + 1; j < papers.length; j++) {
            if (papers[i].title === papers[j].title) { pair = [papers[i].id, papers[j].id]; break }
          }
        }
        if (!pair && scope.length >= 2) pair = [scope[0], scope[1]]
        const [g, f, d] = await Promise.allSettled([
          timeout(api('/graph'), 15000),
          timeout(api('/graph/future-scan', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ scope }),
          }), 15000),
          pair ? timeout(api('/papers/' + pair[0] + '/diff/' + pair[1]), 15000) : Promise.resolve(null),
        ])
        if (g.status === 'fulfilled') ins.graph = g.value
        if (f.status === 'fulfilled' && f.value && f.value.ok) {
          ins.ideas = f.value.ideas || []; ins.stats = f.value.stats || {}
        }
        if (d.status === 'fulfilled' && d.value && d.value.ok !== false) ins.diff = d.value
        if (g.status === 'rejected' && f.status === 'rejected') {
          ins.error = '接口调用失败：' + ((g.reason && g.reason.message) || g.reason)
        }
      } catch (e) {
        ins.error = String(e)
      }
      ins.loading = false
      this.insight = { ...ins }
    },
    async validateIdeas() {
      if (this.validation.loading) return
      this.validation = { ...this.validation, loading: true, error: '' }
      try {
        const r = await api('/graph/idea-validation', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ scope: this.papers.map((p: any) => p.id), max_ideas: 8, max_results: 4 }),
        })
        if (r && r.ok) {
          this.validation = {
            loading: false, ideas: r.ideas || [], open_ideas: r.open_ideas || [],
            stats: r.stats || {}, error: '',
          }
        } else {
          this.validation = { ...this.validation, loading: false, error: (r && r.msg) || '校验失败' }
        }
      } catch (e) {
        this.validation = { ...this.validation, loading: false, error: '校验请求失败：' + e }
      }
    },
    async solveIdea(it: any, i: number) {
      this.ideaSolve = { ...this.ideaSolve, [i]: { loading: true, items: [], error: '' } }
      try {
        const r = await api('/future-work/solve', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: it.text, keywords: it.keywords || [], max_results: 3 }),
        })
        if (r && r.ok) this.ideaSolve = { ...this.ideaSolve, [i]: { loading: false, items: r.candidates || [], error: '' } }
        else this.ideaSolve = { ...this.ideaSolve, [i]: { loading: false, items: [], error: (r && r.msg) || '检索失败' } }
      } catch (e) {
        this.ideaSolve = { ...this.ideaSolve, [i]: { loading: false, items: [], error: String(e) } }
      }
    },
    exportInsight() {
      const ins = this.insight || ({} as any)
      let md = '# 科研助手 · 创新闭环报告\n\n'
      md += '生成时间：' + new Date().toLocaleString() + '\n\n'
      if (ins.diff && ins.diff.stats) {
        const s = ins.diff.stats
        md += '## 1. 版本演进\n'
        md += '- 正文相似度：' + s.body_similarity + '\n'
        md += '- 段落变化：+' + s.added + ' / -' + s.removed + ' / ~' + s.modified + '\n'
        md += '- 参考文献：' + s.refs_before + ' → ' + s.refs_after + '（+' + s.refs_added + ' / -' + s.refs_removed + '）\n\n'
        ;(ins.diff.abstract_changes || []).slice(0, 3).forEach((c: any) => {
          md += '- 摘要变更：\n  - 原文：' + (c.before || '') + '\n  - 新版：' + (c.after || '') + '\n'
        })
        md += '\n'
      }
      if (this.validation.ideas.length) {
        md += '## 2. Future Work 校验结果（程序化：时间线+相似度）\n'
        this.validation.ideas.forEach((it: any, i: number) => {
          md += (i + 1) + '. [' + it.status + '] ' + it.text + '（' + (it.doc_title || '') + '，相似度 ' + (it.max_similarity ?? '-') + '）\n'
        })
        md += '\n'
        if (this.validation.open_ideas.length) {
          md += '### 仍开放的方向（已排除可能已被解决的旧 idea）\n'
          this.validation.open_ideas.forEach((it: any, i: number) => {
            md += (i + 1) + '. [' + it.category + '] ' + it.text + '\n'
          })
          md += '\n'
        }
      } else if ((ins.ideas || []).length) {
        md += '## 2. Future Work（仍开放）\n'
        ins.ideas.forEach((it: any, i: number) => {
          md += (i + 1) + '. [' + it.category + '] ' + it.text + '（' + it.doc_title + '）\n'
        })
        md += '\n'
      }
      if (ins.graph) {
        md += '## 3. 引用图谱\n'
        md += '- 论文节点：' + (ins.graph.nodes || []).length + '，关系边：' + (ins.graph.links || []).length + '\n'
        ;(ins.graph.cornerstone || []).slice(0, 5).forEach((n: any) => {
          md += '- 基石论文：' + n.title + '（PageRank ' + n.pagerank + '，中介中心性 ' + (n.betweenness == null ? '—' : n.betweenness) + '）\n'
        })
        md += '\n'
      }
      md += '---\n由「科研助手 Agent v2.0」自动生成，数据来自已入库论文的解析结果，可回溯到原文页码。\n'
      const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' })
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = '科研助手_创新闭环报告.md'
      document.body.appendChild(a)
      a.click()
      a.remove()
      setTimeout(() => URL.revokeObjectURL(a.href), 3000)
    },
  },
  mounted() { this.loadInsight() },
})
</script>
