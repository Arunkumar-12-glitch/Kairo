// Live state for one signed-in viewer: graph + org (REST), values and incidents (SSE stream).
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, eventsUrl, type Graph, type Incident, type OrgNode, type Snapshot } from './api'

const HISTORY = 60

export type Live = {
  graph: Graph | null
  org: OrgNode[]
  tick: number
  values: Record<string, number>
  history: Record<string, number[]>
  incidents: Incident[]
  connected: boolean
  upsert: (inc: Incident) => void
}

export function useKairo(token: string): Live {
  const [graph, setGraph] = useState<Graph | null>(null)
  const [org, setOrg] = useState<OrgNode[]>([])
  const [tick, setTick] = useState(-1)
  const [values, setValues] = useState<Record<string, number>>({})
  const [history, setHistory] = useState<Record<string, number[]>>({})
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
      const series = await Promise.all(g.nodes.map((n) => api.series(n.id, HISTORY).catch(() => null)))
      if (cancelled) return
      const h: Record<string, number[]> = {}
      series.forEach((s, i) => {
        if (s) h[g.nodes[i].id] = s.values.filter((v): v is number => v !== null)
      })
      setHistory((prev) => {
        // keep anything the stream already appended while history was loading
        for (const [k, v] of Object.entries(prev)) if (h[k]) h[k] = [...h[k], ...v].slice(-HISTORY)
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
        for (const [k, v] of Object.entries(vals)) next[k] = [...(h[k] ?? []), v].slice(-HISTORY)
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
  return { graph, org, tick, values, history, incidents: list, connected, upsert }
}
