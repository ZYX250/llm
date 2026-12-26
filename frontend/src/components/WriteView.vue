<template>
  <section class="panel">
    <div class="panel-head"><h2><span class="m-ico" style="background:linear-gradient(135deg,#fff0e6,#ffdfc4)">✍️</span> 模块六 · 学术写作与可视化 Copilot</h2></div>
    <div class="tabs2">
      <button v-for="wt in writeTabs" :key="wt.key" class="btn small" :class="{active:writeTab===wt.key}" @click="writeTab=wt.key">{{ wt.ico }} {{ wt.name }}</button>
    </div>

    <div class="write-hint">💡 生成内容后可用「📋 复制」直接插入论文：框架→起草骨架，拓扑→插入图表，CSV→自动配 Figure Caption，翻译→学术润色。</div>

    <div v-if="writeTab==='frame'" class="sub">
      <div class="widget"><div class="widget-title">📝 示例 Idea</div>
        <div class="chip-row">
          <button v-for="s in framePresets" :key="s" class="chip" @click="idea=s">{{ s }}</button>
        </div>
      </div>
      <textarea v-model="idea" class="txt big" placeholder="输入研究 idea，例如：基于检索增强的多文档长上下文理解模型"></textarea>
      <button class="btn primary" :disabled="!idea.trim() || frameworkLoading" @click="genFramework">{{ frameworkLoading ? "正在生成…" : "生成无幻觉论文框架" }}</button>
      <div v-if="frameworkLoading" class="out-wrap"><div class="hr-body hr-loading-body">正在调用大模型生成论文骨架，请稍候（约10-20秒）…</div></div>
      <div v-else-if="framework" class="out-wrap"><pre class="out">{{ framework }}</pre><button class="copy-btn" @click="copyText(framework)">📋 复制</button></div>
    </div>

    <div v-if="writeTab==='topo'" class="sub">
      <div class="row2">
        <select v-model="topoKind" class="sel"><option>mermaid</option><option>graphviz</option><option>tikz</option><option>matplotlib</option></select>
        <button v-for="s in topoPresets" :key="s" class="chip" @click="topoPrompt=s">{{ s }}</button>
      </div>
      <textarea v-model="topoPrompt" class="txt big" placeholder="描述要绘制的架构/拓扑，例如：一个RAG检索增强生成流程图"></textarea>
      <button class="btn primary" :disabled="!topoPrompt || topoLoading" @click="genTopology">
        <span v-if="topoLoading" class="spin"></span>{{ topoLoading ? "正在生成…" : "生成绘图脚本" }}
      </button>
      <div v-if="topoLoading" class="out-wrap"><div class="hr-body hr-loading-body">正在调用大模型生成 {{ topoKind }} 脚本，请稍候（约 10~20 秒）…</div></div>
      <div v-else-if="topologyScript" class="out-wrap"><pre class="out">{{ topologyScript }}</pre><button class="copy-btn" @click="copyText(topologyScript)">📋 复制</button></div>
    </div>

    <div v-if="writeTab==='viz'" class="sub">
      <div class="row">
        <select v-model="vizKind" class="sel"><option value="line">折线图</option><option value="bar">柱状图</option><option value="scatter">散点图</option><option value="radar3d">三维图</option></select>
        <input type="file" accept=".csv" ref="csvInput" @change="uploadViz" />
        <button class="btn small" :disabled="!lastCsv" @click="exportTikz">📐 导出 TikZ</button>
      </div>
      <div v-if="vizTikz" class="out-wrap">
        <pre class="out">{{ vizTikz }}</pre>
        <button class="copy-btn" @click="copyText(vizTikz)">📋 复制 TikZ 脚本</button>
      </div>
      <div class="viz-grid" v-if="vizResult.image">
        <img :src="vizResult.image" class="viz-img" />
        <div class="viz-info">
          <div v-html="vizResult.table"></div>
          <div class="caption" v-if="vizResult.caption"><b>Figure Caption：</b>{{ vizResult.caption }}</div>
          <button v-if="vizResult.caption" class="btn small" @click="copyText(vizResult.caption)">📋 复制 Caption</button>
        </div>
      </div>
      <div class="empty" v-if="vizError">{{ vizError }}</div>
    </div>

    <div v-if="writeTab==='trans'" class="sub">
      <div class="widget"><div class="widget-title">🌐 示例文本</div>
        <div class="chip-row"><button class="chip" @click="transText=transPreset">{{ transPreset.slice(0,30) }}…</button></div>
      </div>
      <textarea v-model="transText" class="txt big" placeholder="输入中文摘要或全文"></textarea>
      <button class="btn primary" :disabled="!transText" @click="doTranslate">{{ translating ? "翻译中…" : "翻译为学术英文" }}</button>
      <div v-if="translated" class="out-wrap"><pre class="out">{{ translated }}</pre><button class="copy-btn" @click="copyText(translated)">📋 复制</button></div>
    </div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api, copyText } from '../api'

export default defineComponent({
  name: 'WriteView',
  data() {
    return {
      writeTab: 'frame',
      writeTabs: [
        { key: 'frame', name: '论文框架', ico: '📝' },
        { key: 'topo', name: '拓扑图脚本', ico: '🧩' },
        { key: 'viz', name: 'CSV可视化', ico: '📊' },
        { key: 'trans', name: '学术翻译', ico: '🌐' },
      ],
      idea: '', framework: '', frameworkLoading: false,
      topoKind: 'mermaid', topoPrompt: '', topologyScript: '', topoLoading: false,
      vizKind: 'line', vizResult: {} as any, vizError: '', vizTikz: '', lastCsv: null as any,
      transText: '', translated: '', translating: false,
      framePresets: [
        '基于检索增强的多文档长上下文理解模型',
        '面向科学文献的引用图谱与综述生成',
        '少样本跨语言学术翻译研究',
      ],
      topoPresets: ['RAG检索增强生成流程图', 'Transformer 编码器结构图', '多Agent协作架构图'],
      transPreset: '我们提出了一种基于注意力机制的新型神经网络架构，在多个机器翻译任务上取得了显著效果提升。',
    }
  },
  methods: {
    copyText,
    async genFramework() {
      if (!this.idea.trim() || this.frameworkLoading) return
      this.frameworkLoading = true; this.framework = ''
      try {
        const r = await api('/writing/framework', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ idea: this.idea.trim() }),
        })
        this.framework = r.framework || r.msg || '生成失败，请重试'
      } catch (e) { this.framework = '请求出错：' + e }
      this.frameworkLoading = false
    },
    async genTopology() {
      if (this.topoLoading) return
      this.topoLoading = true; this.topologyScript = ''
      try {
        const fd = new FormData()
        fd.append('kind', this.topoKind); fd.append('prompt', this.topoPrompt)
        const r = await api('/writing/topology', { method: 'POST', body: fd })
        this.topologyScript = r.script || r.msg || '生成失败：后端没有返回脚本内容'
      } catch (e: any) {
        this.topologyScript = '生成失败：' + (e && e.message ? e.message : e)
      } finally {
        this.topoLoading = false
      }
    },
    async uploadViz(e: any) {
      const f = e.target.files[0]
      if (!f) return
      this.lastCsv = f; this.vizTikz = ''
      const fd = new FormData()
      fd.append('file', f); fd.append('kind', this.vizKind)
      const r = await api('/viz/csv', { method: 'POST', body: fd })
      this.vizResult = r.ok ? r : {}; this.vizError = r.msg || ''; e.target.value = ''
    },
    async exportTikz() {
      if (!this.lastCsv) return
      const fd = new FormData()
      fd.append('file', this.lastCsv)
      fd.append('kind', 'tikz')
      fd.append('style', this.vizKind === 'bar' ? 'bar' : 'line')
      try {
        const r = await api('/viz/csv', { method: 'POST', body: fd })
        if (r.ok) { this.vizTikz = r.tikz || ''; this.vizError = '' }
        else this.vizError = r.msg || 'TikZ 导出失败'
      } catch (e: any) {
        this.vizError = 'TikZ 导出失败：' + (e && e.message ? e.message : e)
      }
    },
    async doTranslate() {
      this.translating = true
      const r = await api('/translate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: this.transText }),
      })
      this.translating = false
      this.translated = r.translated || r.msg
    },
  },
})
</script>
