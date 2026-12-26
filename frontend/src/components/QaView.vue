<template>
  <section class="panel">
    <div class="panel-head"><h2><span class="m-ico" style="background:linear-gradient(135deg,#f0e9ff,#ddd2ff)">💬</span> 模块二 · 抗幻觉知识问答</h2><span class="info">RAG 溯源锚点 · 多文跨文献推理</span></div>

    <!-- 小部件：热门问题快捷提问 -->
    <div class="widget">
      <div class="widget-title">🔥 热门问题 · 点击直接提问</div>
      <div class="chip-row">
        <button v-for="q in qaPresets" :key="q" class="chip" @click="askPreset(q)">{{ q }}</button>
      </div>
    </div>

    <!-- 小部件：提问技巧提示 -->
    <div class="qa-tips">
      <div class="qt"><span class="qt-ico">🎯</span><b>问具体数值</b>超参、GPU、数据量等可精确到数字</div>
      <div class="qt"><span class="qt-ico">🔀</span><b>多文对比</b>选择多篇论文可做跨文献推理</div>
      <div class="qt"><span class="qt-ico">📌</span><b>溯源锚点</b>回答自动附原文页码出处</div>
    </div>

    <div class="qa-scope">
      <span>检索范围：</span>
      <button v-for="p in papers" :key="p.id" class="btn small" :class="{ active: qaScope.includes(p.id) }" @click="toggleQaScope(p.id)">{{ p.title.slice(0,14) }}</button>
      <button class="btn small" :class="{ active: qaScope.length===0 }" @click="qaScope=[]">全库 ({{ papers.length }})</button>
    </div>

    <div class="qa-input">
      <textarea v-model="qaQuery" rows="2" placeholder="提问，例如：这篇论文的β_1/β_2 超参数是多少？训练的GPU型号与数量？对比 BERT 与 Transformer Encoder 的关系…" @keyup.ctrl.enter="askQA"></textarea>
      <button class="btn primary" :disabled="!qaQuery || qaLoading" @click="askQA">{{ qaLoading ? "分析中…" : "提问" }}</button>
    </div>

    <div class="chat" v-if="qaAnswer || qaStreamText">
      <div class="qa-conf" v-if="qaConfidence">回答置信度 <span class="conf" :class="'c'+qaConfidence">{{ qaConfidence }}</span>（依据检索命中率估算）</div>
      <div class="qa-conf" v-if="qaVerify">
        引用校验
        <span class="conf" :class="qaVerify.status==='fail' ? 'c低' : (qaVerify.status==='warn' ? 'c中' : 'c高')">{{ qaVerify.status==='fail' ? '未通过' : (qaVerify.status==='warn' ? '存疑' : '通过') }}</span>
        · {{ qaVerify.reason }}
      </div>
      <div class="qa-conf" v-if="qaCritic && (qaCritic.status==='warn' || qaCritic.status==='fail')">
        🤖 Critic 校验
        <span class="conf" :class="qaCritic.status==='fail' ? 'c低' : 'c中'">{{ qaCritic.status==='fail' ? '未通过' : '存疑' }}</span>
        <ul class="critic-issues" v-if="qaCritic.issues && qaCritic.issues.length">
          <li v-for="(it,i) in qaCritic.issues" :key="i"><b>[{{ it.code }}]</b> {{ it.detail }}</li>
        </ul>
      </div>
      <div class="bubble">
        <div class="bubble-tools">
          <button class="copy-btn" @click="copyText(qaStreamText || qaAnswer)">📋 复制</button>
        </div>
        <div v-html="renderRich(qaStreamText || qaAnswer)"></div>
      </div>
      <div class="qa-fb">
        <button class="fb-btn" :class="{active: qaFeedback==='up'}" @click="rateQA(1)">👍 有帮助</button>
        <button class="fb-btn" :class="{active: qaFeedback==='down'}" @click="rateQA(-1)">👎 需改进</button>
        <span class="fb-done" v-if="qaFeedback">已反馈，感谢！</span>
      </div>
      <div v-if="qaSources.length" class="sources">
        <div class="src-title">📌 原文溯源锚点（{{ qaSources.length }}）</div>
        <div v-for="(s,i) in qaSources" :key="i" class="src">
          <div class="src-head"><b>{{ s.title }} · 第 {{ s.page }} 页</b><span class="conf" :class="'c'+(s.confidence||'低')">{{ s.confidence||'低' }}置信</span></div>
          <span class="src-snip">{{ s.snippet }}</span>
        </div>
      </div>
    </div>
  </section>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api, copyText, readSSE } from '../api'
import { appStore } from '../store'
import { renderRich } from '../markdown'

export default defineComponent({
  name: 'QaView',
  data() {
    return {
      qaQuery: '', qaAnswer: '', qaStreamText: '', qaSources: [] as any[], qaScope: [] as string[],
      qaLoading: false, qaConfidence: '', qaVerify: null as any, qaCritic: null as any, qaFeedback: '',
      qaPresets: [
        '这篇论文的β_1/β_2超参数是多少？', '训练用了什么GPU、多少块？',
        '对比 BERT 与 Transformer-Encoder', 'GPT 系列参数量如何增长？',
      ],
    }
  },
  computed: {
    papers(): any[] { return appStore.papers },
    qaRequest(): any { return appStore.qaRequest },
  },
  watch: {
    qaRequest() { this.consumeRequest() },
  },
  methods: {
    renderRich, copyText,
    consumeRequest() {
      const req = appStore.qaRequest
      if (!req) return
      appStore.qaRequest = null
      this.qaScope = [...(req.scope || [])]
      this.qaQuery = req.query || ''
      this.$nextTick(() => { if (this.qaQuery) this.askQA() })
    },
    toggleQaScope(id: string) {
      if (this.qaScope.includes(id)) {
        this.qaScope = this.qaScope.filter((x) => x !== id)
      } else {
        this.qaScope.push(id)
      }
    },
    askPreset(q: string) { this.qaQuery = q; this.askQA() },
    async askQA() {
      if (!this.qaQuery.trim()) return
      this.qaLoading = true
      this.qaAnswer = ''; this.qaStreamText = ''; this.qaSources = []
      this.qaConfidence = ''; this.qaVerify = null; this.qaCritic = null; this.qaFeedback = ''
      const scope = this.qaScope.length ? this.qaScope : this.papers.map((p: any) => p.id)
      const body = { query: this.qaQuery, paper_ids: scope, top_k: 6 }
      try {
        // 手写 SSE 解析而不用 EventSource：问答要 POST 且带 JSON body。
        await readSSE('/qa/stream', body, (j: any) => {
          if (j.delta) this.qaStreamText = (j.replace ? '' : this.qaStreamText) + j.delta
          if (j.sources) this.qaSources = j.sources
          if (j.confidence) this.qaConfidence = j.confidence
          if (j.verify) this.qaVerify = j.verify
          if (j.critic) this.qaCritic = j.critic
        })
      } catch {
        // 流式失败退回同步 /qa：现场网络抖动时宁可慢几秒也要给出答案
        const r = await api('/qa', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
        this.qaAnswer = r.answer || '出错'; this.qaSources = r.sources || []
        this.qaConfidence = r.confidence || ''; this.qaVerify = r.verify || null; this.qaCritic = r.critic || null
      }
      this.qaLoading = false
    },
    async rateQA(v: number) {
      const src = this.qaSources[0]
      const target = (src && (src.title + ' p' + src.page)) || this.qaQuery || 'qa'
      try {
        await api('/search/feedback', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ target, value: v, reason: this.qaCritic ? this.qaCritic.status : '' }),
        })
        this.qaFeedback = v > 0 ? 'up' : 'down'
      } catch { /* 忽略反馈失败 */ }
    },
  },
  mounted() { this.consumeRequest() },
})
</script>
