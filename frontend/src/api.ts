/**
 * api.ts — 前端与后端交互的唯一出口（TypeScript）
 * - `api()`：先取 text 再 parse，后端返回非 JSON（网关错误页）时也能显示原因；
 * - `readSSE()`：统一解析 POST + SSE（QA / Agent），处理半帧缓冲；
 * - 其余是各组件共用的小工具（转义、截断、复制、OCR 判定）。
 */

export interface PaperMeta {
  id: string
  title: string
  filename?: string
  page_count?: number
  ocr_ratio?: number
  used_ocr?: boolean
  [key: string]: any
}

export async function api(url: string, opts: RequestInit = {}): Promise<any> {
  const res = await fetch('/api' + url, opts)
  const text = await res.text()
  try {
    return JSON.parse(text)
  } catch {
    return { msg: text }
  }
}

export async function readSSE(
  url: string,
  body: any,
  onEvent: (obj: any) => void,
  signal?: AbortSignal,
): Promise<void> {
  const resp = await fetch('/api' + url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!resp.ok || !resp.body) throw new Error('HTTP ' + resp.status)
  const reader = resp.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true })
    const parts = buf.split('\n\n')
    buf = parts.pop() || ''
    for (const p of parts) {
      const line = p.trim()
      if (!line.startsWith('data:')) continue
      const data = line.slice(5).trim()
      if (!data || data === '[DONE]') continue
      try {
        onEvent(JSON.parse(data))
      } catch {
        /* 忽略无法解析的帧 */
      }
    }
  }
}

export function esc(t: any): string {
  return String(t == null ? '' : t)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

export function clip(t: any, n: number): string {
  const s = String(t == null ? '' : t)
  return s.length > n ? s.slice(0, n) + '…' : s
}

export function copyText(t: string): void {
  if (navigator.clipboard) navigator.clipboard.writeText(t || '')
}

export function isOcr(p: any): boolean {
  return !!p && (p.ocr_ratio != null ? Number(p.ocr_ratio) >= 0.5 : !!p.used_ocr)
}

export function arxivIdFromUrl(url: string): string {
  const m = String(url || '').match(/\/abs\/([^/?#]+)/)
  return m ? m[1] : ''
}
