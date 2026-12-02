// Live state for one signed-in viewer: graph + org (REST), values and incidents (SSE stream).
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, eventsUrl, type Graph, type Incident, type OrgNode, type Snapshot } from './api'

const LOAD = 168 // one business week of hourly readings, used to learn each metric's normal level
const KEEP = 48 // two business days are drawn

/** A metric's normal level and its usual hour-to-hour spread, learned once from the loaded history. */
export type Baseline = { normal: number; spread: number }

export type Live = {
  graph: Graph | null
  org: OrgNode[]
  tick: number
  values: Record<string, number>
  history: Record<string, number[]>
  baseline: Record<string, Baseline>
  incidents: Incident[]
  connected: boolean
  upsert: (inc: Incident) => void
}

function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b)
  const m = s.length >> 1
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}

function learn(xs: number[]): Baseline {
  const normal = median(xs)
  return { normal, spread: 1.4826 * median(xs.map((x) => Math.abs(x - normal))) }
}

export function useKairo(token: string): Live {
  const [graph, setGraph] = useState<Graph | null>(null)
  const [org, setOrg] = useState<OrgNode[]>([])
  const [tick, setTick] = useState(-1)
  const [values, setValues] = useState<Record<string, number>>({})
  const [history, setHistory] = useState<Record<string, number[]>>({})
  const [baseline, setBaseline] = useState<Record<string, Baseline>>({})
  const [incidents, setIncidents] = useState<Record<string, Incident>>({})
  const [connected, setConnected] = useState(false)
  const lastTick = useRef(-1)

  const upsert = useCallback((inc: Incident) => setIncidents((m) => ({ ...m, [inc.id]: inc })), [])

  // Structure and history. The caller remounts this hook (key = token) when the viewer changes.
  useEffect(() => {
    let cancelled = false
    Promise.all([api.graph(), api.org()]).then(async ([g, o]) => {
      if (cancelled) return
      setGraph(g)
      setOrg(o)
      const series = await Promise.all(g.nodes.map((n) => api.series(n.id, LOAD).catch(() => null)))
      if (cancelled) return
      const h: Record<string, number[]> = {}
      const b: Record<string, Baseline> = {}
      series.forEach((s, i) => {
        if (!s) return
        const xs = s.values.filter((v): v is number => v !== null)
        if (xs.length) b[g.nodes[i].id] = learn(xs)
        h[g.nodes[i].id] = xs.slice(-KEEP)
      })
      setBaseline(b)
      setHistory((prev) => {
        // keep anything the stream already appended while history was loading
        for (const [k, v] of Object.entries(prev)) if (h[k]) h[k] = [...h[k], ...v].slice(-KEEP)
        return h
      })
    })
    return () => {
      cancelled = true
    }
  }, [token])

  // Live stream.
  useEffect(() => {
    const es = new EventSource(eventsUrl())
    const onValues = (t: number, vals: Record<string, number>) => {
      setTick(t)
      setValues(vals)
      if (t === lastTick.current) return
      lastTick.current = t
      setHistory((h) => {
        const next = { ...h }
        for (const [k, v] of Object.entries(vals)) next[k] = [...(h[k] ?? []), v].slice(-KEEP)
        return next
      })
    }
    es.addEventListener('open', () => setConnected(true))
    es.addEventListener('error', () => setConnected(false))
    es.addEventListener('snapshot', (e) => {
      const s: Snapshot = JSON.parse((e as MessageEvent).data)
      setTick(s.tick)
      setValues(s.values)
      lastTick.current = s.tick
      setIncidents(Object.fromEntries(s.incidents.map((i) => [i.id, i])))
    })
    es.addEventListener('metrics.updated', (e) => {
      const d = JSON.parse((e as MessageEvent).data)
      onValues(d.tick, d.values)
    })
    for (const t of ['incident.opened', 'incident.updated', 'incident.escalated', 'incident.resolved']) {
      es.addEventListener(t, (e) => upsert(JSON.parse((e as MessageEvent).data)))
    }
    return () => es.close()
  }, [token, upsert])

  const list = Object.values(incidents).sort((a, b) => b.opened_tick - a.opened_tick)
  return { graph, org, tick, values, history, baseline, incidents: list, connected, upsert }
}
