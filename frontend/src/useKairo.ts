// Live state for one signed-in viewer: graph + org (REST), values and incidents (SSE stream).
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, eventsUrl, type Graph, type Incident, type OrgNode, type Snapshot } from './api'

const LOAD = 168 // readings used to learn each metric's normal level (a week of hours)
const KEEP = 48 // readings drawn (two days of hours)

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
  finished: boolean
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

export function useKairo(token: string, onWorkspaceChange?: () => void): Live {
  const [graph, setGraph] = useState<Graph | null>(null)
  const [org, setOrg] = useState<OrgNode[]>([])
  const [tick, setTick] = useState(-1)
  const [values, setValues] = useState<Record<string, number>>({})
  const [history, setHistory] = useState<Record<string, number[]>>({})
  const [baseline, setBaseline] = useState<Record<string, Baseline>>({})
  const [incidents, setIncidents] = useState<Record<string, Incident>>({})
  const [connected, setConnected] = useState(false)
  const [finished, setFinished] = useState(false)
  const [graphVersion, setGraphVersion] = useState(0)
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

  // Live stream. EventSource cannot send headers, so each connection asks for a one-minute ticket
  // first; on any error the stream is rebuilt with a fresh ticket after a short, growing pause.
  useEffect(() => {
    let es: EventSource | null = null
    let timer: number | undefined
    let stopped = false
    let attempt = 0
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
    const connect = async () => {
      let ticket: string
      try {
        ticket = (await api.ticket()).ticket
      } catch {
        if (!stopped) timer = window.setTimeout(connect, Math.min(15000, 1000 * 2 ** attempt++))
        return
      }
      if (stopped) return
      es = new EventSource(eventsUrl(ticket))
      es.addEventListener('open', () => {
        attempt = 0
        setConnected(true)
      })
      es.addEventListener('error', () => {
        setConnected(false)
        es?.close()
        if (!stopped) timer = window.setTimeout(connect, Math.min(15000, 1000 * 2 ** attempt++))
      })
      es.addEventListener('snapshot', (e) => {
        const s: Snapshot = JSON.parse((e as MessageEvent).data)
        setTick(s.tick)
        setValues(s.values)
        setFinished(s.finished)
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
      es.addEventListener('graph.updated', () => setGraphVersion((v) => v + 1))
      es.addEventListener('workspace.updated', (e) => {
        setFinished(Boolean(JSON.parse((e as MessageEvent).data).finished))
        onWorkspaceChange?.()
      })
    }
    connect()
    return () => {
      stopped = true
      window.clearTimeout(timer)
      es?.close()
    }
  }, [token, upsert, onWorkspaceChange])

  // The cause-and-effect map changed (a link was confirmed): refetch the graph only.
  useEffect(() => {
    if (graphVersion === 0) return
    api.graph().then(setGraph).catch(() => undefined)
  }, [graphVersion])

  const list = Object.values(incidents).sort((a, b) => b.opened_tick - a.opened_tick)
  return { graph, org, tick, values, history, baseline, incidents: list, connected, finished, upsert }
}
