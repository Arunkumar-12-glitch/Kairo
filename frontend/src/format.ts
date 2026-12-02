import type { Graph, Incident } from './api'

const nf0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })
const nf1 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 })
const nf2 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })

export function fmtValue(v: number | undefined, unit: string): string {
  if (v === undefined || Number.isNaN(v)) return '–'
  const a = Math.abs(v)
  const n = a >= 1000 ? nf0.format(v) : a >= 10 ? nf1.format(v) : nf2.format(v)
  return unit === 'USD' ? `$${n}` : n
}

export function fmtUnit(unit: string): string {
  return unit === 'USD' ? '' : unit
}

export function fmtPct(p: number): string {
  // same rounding as the backend narrative, so the headline and the sentence never disagree
  const s = Math.abs(p) >= 10 ? nf0.format(Math.abs(p)) : nf1.format(Math.abs(p))
  return `${p > 0 ? '+' : p < 0 ? '−' : ''}${s}%`
}

export function fmtTicks(t: number): string {
  // one simulator tick = one second of demo time, presented as minutes of business time
  if (t < 60) return `${t}s`
  const m = Math.floor(t / 60)
  return `${m}m ${t % 60}s`
}

export type Focus = {
  rootId: string | null
  targetId: string | null
  path: Set<string>
  pathEdges: Set<string>
  affected: Record<string, number> // id -> delta_pct
}

export function focusOf(inc: Incident | null, g: Graph | null): Focus {
  const empty: Focus = { rootId: null, targetId: null, path: new Set(), pathEdges: new Set(), affected: {} }
  if (!inc || !g) return empty
  const byName = Object.fromEntries(g.nodes.map((n) => [n.name, n.id]))
  const ids = inc.evidence.chain.map((n) => byName[n]).filter(Boolean) as string[]
  const pathEdges = new Set<string>()
  for (let i = 0; i < ids.length - 1; i++) pathEdges.add(`${ids[i]}->${ids[i + 1]}`)
  const rc = inc.evidence.root_cause
  return {
    rootId: rc && rc.visible ? byName[rc.name] ?? null : null,
    targetId: byName[inc.evidence.target.name] ?? null,
    path: new Set(ids),
    pathEdges,
    affected: Object.fromEntries(inc.metrics.map((m) => [m.id, m.delta_pct])),
  }
}

export function verbFor(direction: 'up' | 'down'): string {
  return direction === 'up' ? 'rose' : 'fell'
}
