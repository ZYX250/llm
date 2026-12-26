<template>
  <div class="pet" :style="{ left: petX + 'px', top: petY + 'px' }">
    <div v-if="petOpen" class="pet-card">
      <div class="pet-head">
        <span class="pet-avatar"><svg class="pet-logo" viewBox="0 0 640 512" xmlns="http://www.w3.org/2000/svg"><path fill="currentColor" d="M623.1 136.9l-282.7-101.2c-13.73-4.91-28.7-4.91-42.43 0L16.05 136.9C6.438 140.4 0 149.6 0 160s6.438 19.65 16.05 23.09l76.63 27.39v107.1c0 26.63 40.75 49.21 91.32 61.43C238.5 400.3 276.1 416 320 416s81.5-15.73 136-36.99c50.56-12.22 91.32-34.8 91.32-61.43v-107.1l73.68-26.35V288c0 17.69 14.31 32 32 32s32-14.31 32-32V160C640 149.6 633.6 140.4 623.1 136.9zM320 352c-79.25 0-144-29.76-144-64v-39.75l99.81 35.66c13.73 4.91 28.7 4.91 42.43 0l90.5-32.35V288C464 322.2 399.2 352 320 352z"/></svg></span>
        <div class="pet-hd-txt">
          <div class="pet-name">科研助手 · 桌宠</div>
          <div class="pet-sub">有问题问我 · 可拖动位置</div>
        </div>
        <button class="pet-close" title="收起" @click="petOpen=false">－</button>
      </div>

      <div class="pet-body" ref="petBody">
        <div class="pet-msg" :class="m.role" v-for="(m,i) in petMsgs" :key="i">
          <div class="pet-bubble">{{ m.text }}</div>
        </div>
        <div v-if="petBusy" class="pet-msg assistant"><div class="pet-bubble pet-typing">思考中…</div></div>
      </div>

      <div class="pet-shortcuts">
        <button class="pet-chip" v-for="s in petShortcuts" :key="s.q" @click="petSend(s.q)">{{ s.l }}</button>
      </div>

      <div class="pet-input">
        <input v-model="petInput" placeholder="问我论文相关问题，例如：核心创新点？实验结论？" @keyup.enter="petSend()" />
        <button class="pet-send" :disabled="!petInput || petBusy" @click="petSend()">➤</button>
      </div>
    </div>

    <div class="pet-icon" @mousedown="onPetDown" title="科研助手桌宠">
      <svg class="pet-logo" viewBox="0 0 640 512" xmlns="http://www.w3.org/2000/svg"><path fill="currentColor" d="M623.1 136.9l-282.7-101.2c-13.73-4.91-28.7-4.91-42.43 0L16.05 136.9C6.438 140.4 0 149.6 0 160s6.438 19.65 16.05 23.09l76.63 27.39v107.1c0 26.63 40.75 49.21 91.32 61.43C238.5 400.3 276.1 416 320 416s81.5-15.73 136-36.99c50.56-12.22 91.32-34.8 91.32-61.43v-107.1l73.68-26.35V288c0 17.69 14.31 32 32 32s32-14.31 32-32V160C640 149.6 633.6 140.4 623.1 136.9zM320 352c-79.25 0-144-29.76-144-64v-39.75l99.81 35.66c13.73 4.91 28.7 4.91 42.43 0l90.5-32.35V288C464 322.2 399.2 352 320 352z"/></svg>
    </div>
  </div>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { api } from '../api'
import { appStore } from '../store'

export default defineComponent({
  name: 'PetWidget',
  data() {
    return {
      petOpen: false, petBusy: false, petInput: '', petMsgs: [] as any[],
      petX: null as number | null, petY: null as number | null, petDrag: null as any,
      petShortcuts: [
        { l: '这篇论文讲了什么', q: '这篇论文的核心内容和方法是什么？' },
        { l: '主要创新点', q: '这篇论文的主要创新点是什么？' },
        { l: '实验结论', q: '这篇论文的主要实验结论是什么？' },
        { l: '局限性', q: '这篇论文有哪些局限性或不足？' },
        { l: '和BERT比', q: '这篇论文的方法和 BERT 相比有什么优势？' },
        { l: '帮我写综述', q: '基于已入库论文帮我写一段综述' },
      ],
      _petMove: null as any, _petUp: null as any,
    }
  },
  computed: {
    papers(): any[] { return appStore.papers },
  },
  methods: {
    scrollPet() {
      this.$nextTick(() => {
        const el = this.$refs.petBody as HTMLElement
        if (el) el.scrollTop = el.scrollHeight
      })
    },
    petSend(q?: string) {
      const text = (q || this.petInput).trim()
      if (!text || this.petBusy) return
      this.petInput = ''
      this.petMsgs.push({ role: 'user', text })
      this.scrollPet()
      const local = this.petLocal(text)
      if (local) {
        setTimeout(() => {
          this.petMsgs.push({ role: 'assistant', text: local.text })
          if (local.jump) {
            appStore.view = local.jump
            this.petMsgs.push({ role: 'assistant', text: '已带你到「' + local.jumpName + '」模块 →' })
          }
          this.scrollPet()
        }, 300)
        return
      }
      this.petBusy = true
      const paperIds = this.papers.length ? this.papers.map((p: any) => p.id) : []
      if (!paperIds.length) {
        this.petMsgs.push({ role: 'assistant', text: '还没有已入库的论文哦～先去文献库上传一篇 PDF 吧，我就能基于论文内容回答你了。' })
        this.petBusy = false; this.scrollPet()
        return
      }
      api('/qa', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: text, paper_ids: paperIds, top_k: 6 }),
      })
        .then((r: any) => {
          const ans = r.answer || '抱歉，我在已入库论文里没找到相关内容。'
          let out = ans
          if (r.sources && r.sources.length) {
            const cites = r.sources.slice(0, 3).map((s: any) => `[p.${s.page}]`).join(' ')
            out += '\n\n📚 引用来源：' + cites
          }
          if (r.confidence) out += '\n置信度：' + r.confidence
          this.petMsgs.push({ role: 'assistant', text: out })
        })
        .catch(() => this.petMsgs.push({ role: 'assistant', text: '回答时出错了，稍后再试～' }))
        .finally(() => { this.petBusy = false; this.scrollPet() })
    },
    petLocal(t: string): any {
      const q = t.toLowerCase()
      if (/(你好|hi|hello|嗨|在吗|早上好|下午好|晚上好)/.test(q)) {
        return { text: '你好呀！我是科研助手桌宠 🎓\n我现在能基于你已入库的论文回答问题——试试问：这篇论文讲了什么/主要创新点/实验结论/局限性？' }
      }
      if (/(你会|能做什么|功能|干什么|介绍一下|who are)/.test(q)) {
        return { text: '我能：\n📚 基于已入库论文回答问题（带引用页码）\n📖 帮你跳转到双语阅读/翻译\n🔍 跳转到论文检索\n🕸 跳转到引用图谱\n✍️ 跳转到写作Copilot\n\n点下方快捷按钮试试，或直接问我论文相关问题～' }
      }
      if (/(几点|现在.*时|几点钟|时间)/.test(q)) {
        return { text: '现在是 ' + new Date().toLocaleTimeString('zh-CN', { hour12: false }) }
      }
      if (/(星期|周几|日期|今天.*号)/.test(q)) {
        return { text: '今天是 ' + new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' }) }
      }
      if (/(谢谢|感谢|thank)/.test(q)) return { text: '不客气，随时找我 😊' }
      if (/(解析|上传|入库|导入|文献库)/.test(q)) return { text: '好的，带你去文献库上传/解析 PDF~', jump: 'library', jumpName: '文献库' }
      if (/(图谱|引用关系|基石|综述)/.test(q)) return { text: '带你去引用图谱模块~', jump: 'graph', jumpName: '引用图谱' }
      if (/(问答|提问|知识问答)/.test(q)) return { text: '带你去知识问答模块~', jump: 'qa', jumpName: '智能问答' }
      if (/(检索|搜索|找.*论文|查.*论文)/.test(q)) return { text: '带你去论文检索模块~', jump: 'search', jumpName: '论文检索' }
      if (/(阅读|翻译|对照)/.test(q)) return { text: '带你去双语阅读模块~', jump: 'read', jumpName: '双语阅读' }
      if (/(写作|框架|写.*综述|写.*论文|拓扑|可视化|图表|CSV)/.test(q)) return { text: '带你去写作Copilot模块~', jump: 'write', jumpName: '写作Copilot' }
      return null
    },
    onPetDown(e: any) {
      if (this.petOpen && e.target.closest('.pet-card')) return
      this.petDrag = { sx: e.clientX, sy: e.clientY, ox: this.petX, oy: this.petY, moved: false }
      this._petMove = (ev: any) => this.onPetMove(ev)
      this._petUp = () => this.onPetUp()
      window.addEventListener('mousemove', this._petMove)
      window.addEventListener('mouseup', this._petUp)
      e.preventDefault()
    },
    onPetMove(ev: any) {
      if (!this.petDrag) return
      const dx = ev.clientX - this.petDrag.sx; const dy = ev.clientY - this.petDrag.sy
      if (!this.petDrag.moved && Math.hypot(dx, dy) > 6) this.petDrag.moved = true
      this.petX = Math.max(6, Math.min(window.innerWidth - 96, this.petDrag.ox + dx))
      this.petY = Math.max(6, Math.min(window.innerHeight - 92, this.petDrag.oy + dy))
    },
    onPetUp() {
      const d = this.petDrag
      this.petDrag = null
      if (this._petMove) window.removeEventListener('mousemove', this._petMove)
      if (this._petUp) window.removeEventListener('mouseup', this._petUp)
      if (d && !d.moved) this.petOpen = !this.petOpen
    },
  },
  mounted() {
    this.petX = window.innerWidth - 96
    this.petY = window.innerHeight - 250
    this.petMsgs.push({ role: 'assistant', text: '你好呀 🎓 我是科研助手桌宠～\n我能基于你已入库的论文回答问题，试试点下面快捷按钮，或直接问我：这篇论文讲了什么？' })
  },
})
</script>
