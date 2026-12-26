<template>
  <section class="panel">
    <div class="panel-head">
      <h2><span class="m-ico" style="background:linear-gradient(135deg,#ffe9f2,#ffd4e2)">🕸</span> 模块五 · 引用图谱挖掘与综述</h2>
      <div class="head-right">
        <button class="btn" @click="loadGraph">生成图谱</button>
        <button class="btn primary" :disabled="!graph.nodes.length" @click="genSummary">综述 + 前沿探索</button>
      </div>
    </div>

    <!-- 小部件：图谱统计 -->
    <div class="mini-stats">
      <div class="mini-stat"><div class="ms-num">{{ graph.nodes.length }}</div><div class="ms-label">论文节点</div></div>
      <div class="mini-stat"><div class="ms-num">{{ graph.links.length }}</div><div class="ms-label">关系连线</div></div>
      <div class="mini-stat"><div class="ms-num">{{ (graph.cornerstone||[]).length }}</div><div class="ms-label">基石论文</div></div>
      <div class="mini-stat"><div class="ms-num">{{ (graph.derivative||[]).length }}</div><div class="ms-label">衍生论文</div></div>
    </div>

    <div class="notice" v-if="graph.stats && graph.stats.n_perfunctory">
      🧹 已自动剔除 {{ graph.stats.n_perfunctory }} 条「应付式引用」边（正文用 [n] 引用却从未实际引用，只在参考文献列表出现）；
      保留引用边中实质上下文（core）{{ graph.stats.n_core_cites || 0 }} 条。
    </div>

    <div v-if="graph.nodes.length" class="graph-wrap">
      <div ref="graphEl" class="graph-box"></div>
      <div class="graph-side">
        <div class="pr-block" v-if="(graph.cornerstone||[]).length">
          <h4>🔥 基石论文影响力</h4>
          <div v-for="n in graph.cornerstone.slice(0,4)" :key="n.id" class="pr-item">
            <span class="pr-name">{{ n.title.slice(0,20) }}</span>
            <span class="pr-track"><span class="pr-fill" :style="{ width: (Math.min(n.pagerank,1)*100) + '%' }"></span></span>
            <span class="pr-val">{{ n.pagerank }}</span>
          </div>
        </div>
        <h4>📌 基石论文（PageRank）</h4>
        <ul><li v-for="n in graph.cornerstone" :key="n.id"><b>{{ n.title }}</b> <em>PR {{ n.pagerank }}</em></li></ul>
        <h4>🧩 边缘衍生论文</h4>
        <ul><li v-for="n in graph.derivative" :key="n.id">{{ n.title }}</li></ul>
        <h4 v-if="(graph.filtered_cites||[]).length">🗑 已过滤的应付式引用</h4>
        <ul v-if="(graph.filtered_cites||[]).length">
          <li v-for="(f,i) in graph.filtered_cites.slice(0,6)" :key="i" class="filtered-cite">{{ f.matched_title }}</li>
        </ul>
        <h4>💡 图例</h4>
        <p class="legend"><i class="lg-cite"></i>实线=引用关系&nbsp;<i class="lg-ver"></i>虚线=同源版本（同一 arXiv 编号或标题高度相似）<br/>节点=论文 · 金色=基石 / 蓝色=衍生 / 灰蓝=其他 · 圆圈大小=PageRank；悬停看年份/会议/中介中心性，拖动可调整布局，滚轮缩放</p>
      </div>
    </div>
    <div class="empty" v-if="!graph.nodes.length">上传 ≥2 篇有引用关系的论文后可生成引用图谱</div>
    <div v-if="summaryText" class="gen-box">
      <h4>领域简短综述</h4><p>{{ summaryText }}</p>
      <h4>前沿探索（Future Work 提炼）</h4><pre>{{ futureText }}</pre>
    </div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api } from '../api'
import { appStore } from '../store'

export default defineComponent({
  name: 'GraphView',
  data() {
    return {
      graph: { nodes: [] as any[], links: [] as any[], cornerstone: [] as any[], derivative: [] as any[], stats: {} as Record<string, any>, filtered_cites: [] as any[] },
      summaryText: '', futureText: '',
    }
  },
  computed: {
    papers(): any[] { return appStore.papers },
  },
  methods: {
    async loadGraph() {
      const r = await api('/graph')
      this.graph = { ...this.graph, ...r }
      this.$nextTick(() => this.renderGraph())
    },
    renderGraph() {
      if (!this.graph.nodes.length || !this.$refs.graphEl) return
      const echarts: any = (window as any).echarts
      if (!echarts) return
      if ((this as any)._graphChart) (this as any)._graphChart.dispose()
      const chart = echarts.init(this.$refs.graphEl as HTMLElement)
      const core = new Set((this.graph.cornerstone || []).map((c: any) => c.id))
      const deriv = new Set((this.graph.derivative || []).map((c: any) => c.id))
      const maxPr = Math.max(...this.graph.nodes.map((n: any) => n.pagerank || 0), 0.0001)
      const nodes = this.graph.nodes.map((n: any) => ({
        id: n.id, name: n.title.slice(0, 24),
        symbolSize: 16 + 30 * ((n.pagerank || 0) / maxPr),
        itemStyle: { color: core.has(n.id) ? '#f0b23f' : (deriv.has(n.id) ? '#3aa7d8' : '#7a8fd8') },
      }))
      // 引用边实线蓝色（core 更粗）、同源版本边虚线灰色；只有被校验为实质引用的边才画出来
      const links = this.graph.links.map((l: any) => {
        const lvl = (l.quality || {}).level
        return {
          source: l.source, target: l.target, value: l.type,
          lineStyle: l.type === 'version'
            ? { type: 'dashed', color: '#8b93ad', width: 1.2, curveness: 0.1 }
            : { type: 'solid', color: '#3b6fd4', width: lvl === 'core' ? 2.6 : 1.6, curveness: 0.2 },
        }
      })
      chart.setOption({
        tooltip: {
          formatter: (p: any) => {
            if (p.dataType !== 'node') return ''
            const x = this.graph.nodes.find((n: any) => n.id === p.data.id) || {}
            const bits = [x.title || p.data.name]
            if (x.year) bits.push('年份 ' + x.year)
            if (x.venue) bits.push(x.venue)
            if (x.pagerank != null) bits.push('PageRank ' + Number(x.pagerank).toFixed(3))
            if (x.betweenness != null) bits.push('中介中心性 ' + Number(x.betweenness).toFixed(3))
            return bits.join('<br/>')
          },
        },
        series: [{
          type: 'graph', layout: 'force', roam: true, draggable: true, data: nodes, links,
          label: { show: true, fontSize: 10 }, force: { repulsion: 320, edgeLength: 90 },
          lineStyle: { color: '#99a', curveness: 0.2 }, emphasis: { focus: 'adjacency' },
        }],
      })
      ;(this as any)._graphChart = chart
    },
    async genSummary() {
      const r = await api('/graph/summary', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scope: this.papers.map((p: any) => p.id) }),
      })
      this.summaryText = r.summary || r.msg
      this.futureText = r.future || ''
    },
  },
  mounted() { this.loadGraph() },
  beforeUnmount() {
    if ((this as any)._graphChart) (this as any)._graphChart.dispose()
  },
})
</script>
