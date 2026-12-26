/**
 * store.ts — 极简响应式共享状态（替代原先全部塞在 App.vue 里的跨模块变量）
 * - papers：文献库镜像，供首页/阅读/问答/图谱等模块共用；
 * - view：当前激活模块（侧栏、首页卡片、Agent 跳转都改它）；
 * - qaRequest：从其它模块发起「就本文提问 / 预设问题」的一次性请求，QaView 消费后清空。
 */
import { reactive } from 'vue'
import { api, type PaperMeta } from './api'

export const appStore = reactive({
  view: 'home',
  papers: [] as PaperMeta[],
  papersLoaded: false,
  qaRequest: null as null | { query: string; scope: string[] },
})

export async function loadPapers(): Promise<PaperMeta[]> {
  try {
    const r = await api('/papers')
    appStore.papers = r.papers || []
  } catch {
    /* 保留旧列表，避免极端网络错误把界面清空 */
  }
  appStore.papersLoaded = true
  return appStore.papers
}

export function go(view: string): void {
  appStore.view = view
}

export function askInQa(query: string, scope: string[] = []): void {
  appStore.qaRequest = { query, scope }
  appStore.view = 'qa'
}
