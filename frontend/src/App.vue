<template>
  <div class="app">
    <!-- ===== 左侧功能导航栏 ===== -->
    <aside class="sidebar">
      <div class="brand">
        <svg class="logo" viewBox="0 0 640 512" xmlns="http://www.w3.org/2000/svg" aria-label="学位帽">
          <path fill="#ffffff" d="M623.1 136.9l-282.7-101.2c-13.73-4.91-28.7-4.91-42.43 0L16.05 136.9C6.438 140.4 0 149.6 0 160s6.438 19.65 16.05 23.09l76.63 27.39v107.1c0 26.63 40.75 49.21 91.32 61.43C238.5 400.3 276.1 416 320 416s81.5-15.73 136-36.99c50.56-12.22 91.32-34.8 91.32-61.43v-107.1l73.68-26.35V288c0 17.69 14.31 32 32 32s32-14.31 32-32V160C640 149.6 633.6 140.4 623.1 136.9zM320 352c-79.25 0-144-29.76-144-64v-39.75l99.81 35.66c13.73 4.91 28.7 4.91 42.43 0l90.5-32.35V288C464 322.2 399.2 352 320 352z"/>
        </svg>
        <div class="brand-txt">
          <div class="brand-name">科研助手</div>
          <div class="brand-sub">Agent 应用系统</div>
        </div>
      </div>

      <div class="side-block">
        <div class="side-title">控制台</div>
        <button class="nav-item" :class="{ active: view === 'home' }" @click="go('home')">
          <span class="ni-ico">🏠</span>统一入口
        </button>
      </div>

      <div class="side-block">
        <div class="side-title">六大功能模块</div>
        <button v-for="t in mods" :key="t.key" class="nav-item" :class="{ active: view === t.key }" @click="go(t.key)">
          <span class="ni-ico">{{ t.ico }}</span>
          <span class="ni-name">{{ t.name }}</span>
          <span v-if="modHint[t.key]" class="ni-hint">{{ modHint[t.key] }}</span>
        </button>
      </div>

      <div class="side-foot">科研助手 Agent v2.1<br/>Function Calling · RAG · 图谱 · 写作</div>
    </aside>

    <!-- ===== 右侧主区域：各功能模块已拆分为独立组件 ===== -->
    <main class="main">
      <HomeView v-if="view === 'home'" />
      <LibraryView v-else-if="view === 'library'" />
      <QaView v-else-if="view === 'qa'" />
      <ReadView v-else-if="view === 'read'" />
      <SearchView v-else-if="view === 'search'" />
      <GraphView v-else-if="view === 'graph'" />
      <InsightView v-else-if="view === 'insight'" />
      <WriteView v-else-if="view === 'write'" />
    </main>

    <PetWidget />
  </div>
</template>

<script lang="ts">
import { defineComponent } from 'vue'
import { appStore, go, loadPapers } from './store'
import HomeView from './components/HomeView.vue'
import LibraryView from './components/LibraryView.vue'
import QaView from './components/QaView.vue'
import ReadView from './components/ReadView.vue'
import SearchView from './components/SearchView.vue'
import GraphView from './components/GraphView.vue'
import InsightView from './components/InsightView.vue'
import WriteView from './components/WriteView.vue'
import PetWidget from './components/PetWidget.vue'

export default defineComponent({
  name: 'ResearchAssistant',
  components: {
    HomeView, LibraryView, QaView, ReadView, SearchView,
    GraphView, InsightView, WriteView, PetWidget,
  },
  data() {
    return {
      mods: [
        { key: 'library', name: '文献库', ico: '📁' },
        { key: 'qa', name: '智能问答', ico: '💬' },
        { key: 'read', name: '双语阅读', ico: '📖' },
        { key: 'search', name: '检索追踪', ico: '🔍' },
        { key: 'graph', name: '引用图谱', ico: '🕸' },
        { key: 'write', name: '写作Copilot', ico: '✍️' },
        { key: 'insight', name: '创新闭环', ico: '✨' },
      ],
      modHint: {
        library: '上传 / OCR / 去重',
        qa: 'RAG 溯源问答',
        read: '中英对照 / 双向引用',
        search: 'arXiv 检索追踪',
        graph: '基石 / 综述',
        write: '框架 / 可视化',
        insight: '版本 · 未来 · 图谱',
      } as Record<string, string>,
    }
  },
  computed: {
    view(): string { return appStore.view },
  },
  methods: {
    go(view: string) { go(view) },
  },
  mounted() {
    loadPapers()
  },
})
</script>
