/**
 * markdown.ts — 轻量富文本渲染：Markdown 子集 + KaTeX 公式
 * QA 回答与阅读正文共用，公式统一走 window.katex（index.html 引入）。
 */
import { esc } from './api'

function katexLib(): any {
  return typeof window !== 'undefined' ? (window as any).katex : null
}

/** 把独立的 LaTeX 渲染为 KaTeX HTML；失败/未加载时降级为等宽文本。 */
export function renderFormula(latex: string, display = false): string {
  const katex = katexLib()
  const tex = String(latex == null ? '' : latex)
  if (katex && katex.renderToString) {
    try {
      return katex.renderToString(tex, { displayMode: display, throwOnError: false })
    } catch {
      /* 降级 */
    }
  }
  return '<code class="math-fallback">' + esc(tex) + '</code>'
}

/** 把 Markdown 子集与 `$...$` / `\(...\)` / `\[...\]` 公式渲染成 HTML。 */
export function renderRich(t: string): string {
  if (!t) return ''
  const katex = katexLib()
  const re = /\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)|\$\$[\s\S]*?\$\$|\$[^$\n]+?\$/g
  const parts: Array<{ type: string; s: string }> = []
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(t)) !== null) {
    if (m.index > last) parts.push({ type: 'text', s: t.slice(last, m.index) })
    parts.push({ type: 'math', s: m[0] })
    last = m.index + m[0].length
  }
  if (last < t.length) parts.push({ type: 'text', s: t.slice(last) })
  return parts
    .map((p) => {
      if (p.type === 'text') {
        let s = esc(p.s)
        s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        s = s.replace(/`([^`]+)`/g, '<code>$1</code>')
        return s.replace(/\n/g, '<br/>')
      }
      const raw = p.s
      let display = false
      let tex: string
      if (raw.startsWith('\\[') || raw.startsWith('$$')) {
        display = true
        tex = raw.slice(2, -2)
      } else if (raw.startsWith('\\(')) {
        tex = raw.slice(2, -2)
      } else {
        tex = raw.slice(1, -1)
      }
      if (katex && katex.renderToString) {
        try {
          return katex.renderToString(tex, { displayMode: display, throwOnError: false })
        } catch {
          return esc(raw)
        }
      }
      return esc(raw)
    })
    .join('')
}
