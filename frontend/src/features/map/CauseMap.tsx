// The cause map: departments as lanes, metrics placed left to right by how far downstream they sit, and the
// confirmed connections between them. The table below carries the same information for screen readers and
// is where department leads confirm or reject proposed connections.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useMemo, useState } from 'react'

import { ApiError, api, call } from '../../api/client'
import { type CauseMap as MapT, type Link as LinkT, linksQuery, mapQuery } from '../../api/queries'
import { can, useSession } from '../../api/session'
import { formatValue, plural } from '../../lib/format'
import { GLOSSARY } from '../../lib/glossary'
import { Button, InlineAlert, KpiRow, PageBody, PageHeader, Panel, ScopeNote, Skeleton, Table } from '../../ui'
import styles from './CauseMap.module.css'

const NODE_W = 176
const NODE_H = 54
const COL_W = 236
const LANE_H = 92
const LABEL_W = 148
const LANE_PAD = 19
const ROW_GAP = 12

function layout(map: MapT) {
  const ids = map.lanes.flatMap((l) => l.nodes.map((n) => n.metric_id))
  const parents = new Map<string, string[]>(ids.map((id) => [id, []]))
  for (const e of map.edges) parents.get(e.effect)?.push(e.cause)
  const depth = new Map<string, number>()
  const visit = (id: string, seen: Set<string>): number => {
    if (depth.has(id)) return depth.get(id) as number
    if (seen.has(id)) return 0
    seen.add(id)
    const d = Math.max(-1, ...(parents.get(id) ?? []).filter((p) => parents.has(p)).map((p) => visit(p, seen))) + 1
    depth.set(id, d)
    return d
  }
  ids.forEach((id) => visit(id, new Set()))
  const pos = new Map<string, { x: number; y: number }>()
  const lanes: { top: number; height: number }[] = []
  let top = 0
  for (const lane of map.lanes) {
    const used = new Map<number, number>()
    for (const n of lane.nodes) {
      const d = depth.get(n.metric_id) ?? 0
      const k = used.get(d) ?? 0
      used.set(d, k + 1)
      pos.set(n.metric_id, { x: LABEL_W + d * COL_W, y: top + LANE_PAD + k * (NODE_H + ROW_GAP) })
    }
    const rows = Math.max(1, ...used.values())
    const height = Math.max(LANE_H, LANE_PAD * 2 + rows * NODE_H + (rows - 1) * ROW_GAP)
    lanes.push({ top, height })
    top += height
  }
  const cols = Math.max(1, ...[...depth.values()].map((d) => d + 1))
  return { pos, lanes, width: LABEL_W + cols * COL_W, height: top }
}

function Diagram({ map }: { map: MapT }) {
  const { pos, lanes, width, height } = useMemo(() => layout(map), [map])
  const onPath = new Set(map.paths.flatMap((p) => p.flatMap((id, i) => (i ? [`${p[i - 1]}>${id}`] : []))))
  return (
    <div className={styles.scroller}>
      <div className={styles.canvas} style={{ width, height }} aria-hidden="true">
        {map.lanes.map((lane, i) => (
          <div key={lane.unit_id} className={styles.lane} style={{ top: lanes[i].top, height: lanes[i].height }}>
            <span className={styles.laneName}>{lane.name}</span>
          </div>
        ))}
        <svg width={width} height={height} className={styles.edges}>
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" className={styles.arrowHead} />
            </marker>
            <marker id="arrowHot" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" className={styles.arrowHot} />
            </marker>
          </defs>
          {map.edges.map((e) => {
            const a = pos.get(e.cause)
            const b = pos.get(e.effect)
            if (!a || !b) return null
            const x1 = a.x + NODE_W
            const y1 = a.y + NODE_H / 2
            const x2 = b.x - 4
            const y2 = b.y + NODE_H / 2
            const back = x2 < x1 + 8
            const mid = back ? Math.max(x1, b.x + NODE_W) + 40 : (x1 + x2) / 2
            const d = back
              ? `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${b.x + NODE_W},${y2}`
              : `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`
            const hot = onPath.has(`${e.cause}>${e.effect}`)
            return (
              <path key={e.id} d={d} className={`${styles.edge} ${hot ? styles.hot : ''} ${e.status === 'proposed' ? styles.proposed : ''}`}
                markerEnd={`url(#${hot ? 'arrowHot' : 'arrow'})`} />
            )
          })}
        </svg>
        {map.lanes.flatMap((lane) => lane.nodes.map((n) => {
          const p = pos.get(n.metric_id)
          if (!p) return null
          return (
            <div key={n.metric_id} className={`${styles.node} ${styles[n.status]}`}
              style={{ left: p.x, top: p.y, width: NODE_W, height: NODE_H }}>
              <span className={styles.nodeName}>{n.name}</span>
              <span className={`num ${styles.nodeValue}`}>{formatValue(n.value, n.unit)}</span>
            </div>
          )
        }))}
      </div>
    </div>
  )
}

const VALIDATION: Record<string, string> = {
  supported: 'Data agrees',
  unsupported: "Data doesn't show it",
  untestable: 'Not enough data to test',
  unvalidated: 'Not tested yet',
}

function Connections({ links }: { links: LinkT[] }) {
  const queryClient = useQueryClient()
  const session = useSession()
  const [error, setError] = useState<string | null>(null)
  const decide = useMutation({
    mutationFn: ({ id, verb }: { id: string; verb: 'confirm' | 'reject' }) => verb === 'confirm'
      ? call(api.POST('/api/v1/links/{link_id}/confirm', { params: { path: { link_id: id } } }))
      : call(api.POST('/api/v1/links/{link_id}/reject', { params: { path: { link_id: id } } })),
    onSuccess: () => {
      setError(null)
      void queryClient.invalidateQueries({ queryKey: ['links'] })
      void queryClient.invalidateQueries({ queryKey: ['map'] })
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : 'That did not work. Try again.'),
  })
  const suggest = useMutation({
    mutationFn: () => call(api.POST('/api/v1/links/suggest')),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['links'] }),
  })
  const proposed = links.filter((l) => l.status === 'proposed')
  const rows = [...proposed, ...links.filter((l) => l.status === 'approved')]
  return (
    <>
      {error && <InlineAlert tone="error">{error}</InlineAlert>}
      {can(session, 'metrics.manage') && (
        <div className={styles.toolbar}>
          <Button size="s" isPending={suggest.isPending} onPress={() => suggest.mutate()}>Suggest connections from data</Button>
          {suggest.data && <span role="status" className={styles.muted}>{suggest.data.count ? `${plural(suggest.data.count, 'suggestion')} added below.` : 'No new connections found.'}</span>}
        </div>
      )}
      <Table>
        <thead>
          <tr><th scope="col">Cause</th><th scope="col">Effect</th><th scope="col">Delay</th><th scope="col">Evidence</th><th scope="col">Sign-off</th></tr>
        </thead>
        <tbody>
          {rows.map((l) => (
            <tr key={l.id} className={l.status === 'proposed' ? styles.proposedRow : undefined}>
              <td>{l.cause.id && l.cause.visible ? <Link to="/data/metrics/$id" params={{ id: l.cause.id }}>{l.cause.name}</Link> : l.cause.name}<span className={styles.unit}>{l.cause.unit_name}</span></td>
              <td>{l.effect.id && l.effect.visible ? <Link to="/data/metrics/$id" params={{ id: l.effect.id }}>{l.effect.name}</Link> : l.effect.name}<span className={styles.unit}>{l.effect.unit_name}</span></td>
              <td className="num">{l.lag_min === l.lag_max ? `${l.lag_max}` : `${l.lag_min}–${l.lag_max}`} steps</td>
              <td>{VALIDATION[l.validation]}{l.provenance === 'data_suggested' ? ', suggested by Kairo' : ''}</td>
              <td>
                {l.status === 'approved' ? <span className={styles.ok}>Confirmed</span> : (
                  <div className={styles.sides}>
                    {l.sides.map((s) => (
                      <span key={s.unit_id} className={s.confirmed_at ? styles.ok : styles.wait}>
                        {s.unit_name}: {s.confirmed_at ? `confirmed${s.confirmed_by ? ` by ${s.confirmed_by}` : ''}` : 'waiting'}
                      </span>
                    ))}
                    {(l.can_confirm || l.can_reject) && (
                      <span className={styles.rowButtons}>
                        {l.can_confirm && <Button size="s" variant="primary" onPress={() => decide.mutate({ id: l.id, verb: 'confirm' })}>Confirm</Button>}
                        {l.can_reject && <Button size="s" variant="quiet" onPress={() => decide.mutate({ id: l.id, verb: 'reject' })}>Reject</Button>}
                      </span>
                    )}
                  </div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
    </>
  )
}

export function CauseMap() {
  const session = useSession()
  const map = useQuery(mapQuery)
  const links = useQuery(linksQuery)
  const proposed = links.data?.filter((l) => l.status === 'proposed').length ?? 0
  return (
    <>
      <PageHeader
        title="Cause map"
        scope={<ScopeNote scope={session.scope} explain={GLOSSARY.scope} />}
        description="Which metrics drive which. Kairo follows these connections to trace a change back to where it started."
      />
      <PageBody>
        {map.data && links.data && (
          <KpiRow label="Cause map summary" items={[
            { label: 'Metrics', value: String(map.data.lanes.reduce((n, l) => n + l.nodes.length, 0)) },
            { label: 'Confirmed connections', value: String(links.data.filter((l) => l.status === 'approved').length), help: GLOSSARY.connection },
            { label: 'Waiting for sign-off', value: String(proposed), help: GLOSSARY.signOff },
          ]} />
        )}
        <div className={styles.stack}>
          <Panel id="map" title="Map" meta={map.data?.hidden_departments ? `${plural(map.data.hidden_departments, 'department')} outside your view` : undefined}>
            {map.data ? (
              map.data.lanes.length ? <>
                <Diagram map={map.data} />
                <p className={styles.legend}>
                  <span><i className={`${styles.swatch} ${styles.cause}`} /> Where a problem started</span>
                  <span><i className={`${styles.swatch} ${styles.affected}`} /> Affected by it</span>
                  <span><i className={styles.dash} /> Waiting for sign-off</span>
                </p>
              </> : <p className={styles.muted}>No metrics yet.</p>
            ) : <Skeleton height={320} />}
          </Panel>
          <Panel id="connections" title="Connections" help={GLOSSARY.signOff} meta={proposed ? `${proposed} waiting` : undefined}>
            {links.data ? <Connections links={links.data} /> : <Skeleton height={200} />}
          </Panel>
        </div>
      </PageBody>
    </>
  )
}
