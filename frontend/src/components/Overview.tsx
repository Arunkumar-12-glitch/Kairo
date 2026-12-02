import { useMemo } from 'react'
import { api, type Graph, type Incident, type Me, type OrgNode } from '../api'
import { usePoll } from '../usePoll'
import type { View } from './TopBar'
import type { Live } from '../useKairo'
import { layoutLanes } from '../layout'
import { fmtMoney, fmtPct, fmtUnit, fmtValue, verbFor } from '../format'
import { useTime, useWorkspace } from '../workspace'
import { firstName, hueFor } from '../people'
import { Avatar } from './Avatar'
import { Sparkline } from './Sparkline'

type Props = { me: Me; live: Live; refreshKey: unknown; onReview: (incidentId: string) => void; onOpen: (v: View) => void }

type DeptState = { kind: 'normal' | 'source' | 'affected'; text: string }

export function Overview({ me, live, refreshKey, onReview, onOpen }: Props) {
  const { graph, org, tick, incidents } = live
  const { info } = useWorkspace()
  const time = useTime()
  const clients = usePoll(api.clients, refreshKey, 15_000).data?.clients ?? []
  const viewerName = firstName(me.acting_as ?? me.name)
  const hour = tick < 0 ? null : time.hour(tick)
  const company = org.find((o) => o.parent === null)?.name ?? 'the company'
  const scopeNames = me.scopes.map((s) => org.find((o) => o.id === s.org_node)?.name).filter(Boolean) as string[]
  const wholeCompany = me.scopes.some((s) => org.find((o) => o.id === s.org_node)?.parent === null)
  const scopeLabel = wholeCompany ? company : listJoin(scopeNames)

  const active = incidents.filter((i) => i.status !== 'resolved')
  const resolved = incidents.filter((i) => i.status === 'resolved').slice(0, 4)
  const lanes = useMemo(() => (graph ? layoutLanes(graph, org) : null), [graph, org])
  const states = useMemo(() => (graph ? deptStates(active, graph, org) : {}), [active, graph, org])
  const affected = useMemo(() => {
    const m: Record<string, number> = {}
    for (const i of active) for (const x of i.metrics) m[x.id] ??= x.delta_pct
    return m
  }, [active])
  const rootIds = useMemo(() => new Set(active.map((i) => rootIdOf(i, graph)).filter(Boolean)), [active, graph])

  return (
    <div className="overview">
      <div className="overview__inner">
        <header className="greet">
          <h1 className="greet__hello">
            {hour === null ? 'Hello' : hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'}, {viewerName}
          </h1>
          <p className="greet__summary">{summary(active, graph, scopeLabel)}</p>
          {info?.paused && !me.acting_as && (
            <p className="greet__todo">
              Your data is paused at its last historical reading. Review the suggested links, then choose Start replay to play the
              rest as if it were arriving live.
            </p>
          )}
          {info && info.pending_links > 0 && !me.acting_as && (
            <p className="greet__todo">
              {info.pending_links} suggested {info.pending_links === 1 ? 'link between your metrics needs' : 'links between your metrics need'} your
              confirmation before Kairo traces causes along {info.pending_links === 1 ? 'it' : 'them'}.{' '}
              <button className="link" onClick={() => onOpen('links')}>Review</button>
            </p>
          )}
        </header>

        <div className="glance" role="list" aria-label="At a glance">
          {clients.length > 0 && (
            <GlanceTile
              label="Revenue, last 24 hours"
              value={fmtMoney(clients.reduce((s, c) => s + (c.revenue_24h ?? 0), 0))}
              note={`from ${clients.length} client accounts`}
              onClick={() => onOpen('clients')}
            />
          )}
          <GlanceTile
            label="Open problems"
            value={String(active.length)}
            note={active.length ? `${active.filter((i) => i.escalations > 0).length} escalated` : 'All clear'}
            tone={active.length ? 'cause' : undefined}
            onClick={() => onOpen('map')}
          />
          {clients.length > 0 && (
            <GlanceTile
              label="Clients at risk"
              value={String(clients.filter((c) => c.status === 'at_risk').length)}
              note={`${clients.filter((c) => c.renewal_in_days !== null && c.renewal_in_days <= 7).length} renewals this week`}
              tone={clients.some((c) => c.status === 'at_risk') ? 'ripple' : undefined}
              onClick={() => onOpen('clients')}
            />
          )}
          {active.some((i) => i.action) && (
            <GlanceTile
              label="Cost so far"
              value={fmtMoney(
                active.reduce((s, i) => s + Math.abs((i.action?.est_impact_per_tick ?? 0) * Math.max(1, tick - i.opened_tick)), 0),
              )}
              note="while problems stay open"
              tone="cause"
              onClick={() => onOpen('map')}
            />
          )}
        </div>

        <section className="section" aria-labelledby="open-h">
          <h2 id="open-h" className="section__title">
            Open problems{active.length > 0 && <span className="section__count">{active.length}</span>}
          </h2>
          {active.length ? (
            <div className="problems">
              {active.map((i) => (
                <ProblemCard key={i.id} inc={i} tick={tick} graph={graph} org={org} me={me} onReview={() => onReview(i.id)} />
              ))}
            </div>
          ) : (
            <p className="section__empty">
              Nothing is open. When a number moves, Kairo traces it to its cause and suggests who should act.
            </p>
          )}
        </section>

        {graph && lanes && (
          <section className="section" aria-labelledby="dept-h">
            <h2 id="dept-h" className="section__title">Departments</h2>
            <div className="depts">
              {lanes.lanes.map((l) => {
                const unit = org.find((o) => o.id === l.id)
                const hue = hueFor(l.id, org)
                const st = states[l.id] ?? { kind: 'normal', text: 'Running normally' }
                return (
                  <article key={l.id} className="dept" style={{ '--hue': hue } as React.CSSProperties}>
                    <header className="dept__head">
                      <h3 className="dept__name">{l.name}</h3>
                      {unit?.lead && (
                        <span className="dept__lead">
                          <Avatar name={unit.lead.name} hue={hue} size={22} />
                          <span>{firstName(unit.lead.name)}</span>
                        </span>
                      )}
                    </header>
                    <p className={`dept__status dept__status--${st.kind}`}>{st.text}</p>
                    <ul className="kpis">
                      {graph.nodes
                        .filter((n) => n.org_node === l.id)
                        .map((n) => {
                          const d = affected[n.id]
                          const cls = rootIds.has(n.id) ? ' kpi--root' : d !== undefined ? ' kpi--ripple' : ''
                          return (
                            <li key={n.id} className={`kpi${cls}`}>
                              <span className="kpi__name">{n.name}</span>
                              <span className="kpi__meta">
                                <span className="kpi__value">
                                  {fmtValue(live.values[n.id], n.unit)}
                                  {fmtUnit(n.unit) && <span className="kpi__unit"> {fmtUnit(n.unit)}</span>}
                                </span>
                                <span className="kpi__dev">{d !== undefined ? `${fmtPct(d)} vs normal` : 'Normal'}</span>
                              </span>
                              <Sparkline values={live.history[n.id] ?? []} baseline={live.baseline[n.id]} width={64} height={20} className="kpi__spark" />
                            </li>
                          )
                        })}
                    </ul>
                  </article>
                )
              })}
              {lanes.hiddenUnits.length > 0 && (
                <article className="dept dept--hidden">
                  <h3 className="dept__name">Outside your view</h3>
                  <p className="dept__status">
                    {listJoin(lanes.hiddenUnits)} {lanes.hiddenUnits.length === 1 ? 'is' : 'are'} not shared with you. When a cause
                    starts there, Kairo tells you which department to ask.
                  </p>
                </article>
              )}
            </div>
          </section>
        )}

        {resolved.length > 0 && (
          <section className="section" aria-labelledby="done-h">
            <h2 id="done-h" className="section__title">Recently resolved</h2>
            <ul className="resolved">
              {resolved.map((i) => (
                <li key={i.id}>
                  <span>{headline(i)}</span>
                  <span className="muted">{time.duration(Math.max(0, tick - i.updated_tick))} ago</span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  )
}

function ProblemCard({ inc, tick, graph, org, me, onReview }: { inc: Incident; tick: number; graph: Graph | null; org: OrgNode[]; me: Me; onReview: () => void }) {
  const time = useTime()
  const ev = inc.evidence
  const rc = ev.root_cause
  const rootNode = graph?.nodes.find((n) => n.id === rootIdOf(inc, graph))
  const age = Math.max(0, tick - inc.opened_tick)
  const slaLeft = inc.sla_due_tick !== null ? inc.sla_due_tick - tick : null
  const ownerOrg = inc.owner ? org.find((o) => o.name === inc.owner!.org_node) : undefined
  const ownerHue = ownerOrg ? hueFor(ownerOrg.id, org) : '#4a5562'
  const mine = inc.owner && firstName(inc.owner.user) === firstName(me.acting_as ?? me.name)
  const done = inc.status === 'actioned'
  const cost = inc.action ? inc.action.est_impact_per_tick * Math.max(1, age) : 0

  return (
    <article className={`problem${done ? ' problem--done' : ''}`}>
      <div className="problem__main">
        <div className="problem__meta">
          <span className="status">{done ? 'Action approved' : inc.status === 'acknowledged' ? 'Acknowledged' : 'Open'}</span>
          <span>Opened {time.duration(age)} ago</span>
          {mine && !done && <span className="problem__mine">Waiting on you</span>}
        </div>
        <h3 className="problem__title">{headline(inc)}</h3>
        <p className="problem__cause">
          {rc && rc.visible && rootNode ? (
            <>
              <span className="cause-dot" aria-hidden />
              Traced to <strong>{rc.name}</strong> in {rootNode.org_name}
              {rc.change_pct !== null && <> ({fmtPct(rc.change_pct)})</>}
            </>
          ) : ev.outside_scope ? (
            <>The cause is upstream in {ev.outside_scope.unit}, outside your view.</>
          ) : (
            <>No upstream cause found yet.</>
          )}
        </p>
      </div>
      <dl className="problem__facts">
        {inc.owner && (
          <div>
            <dt>Owner</dt>
            <dd className="who">
              <Avatar name={inc.owner.user} hue={ownerHue} size={20} />
              {firstName(inc.owner.user)}
            </dd>
          </div>
        )}
        {slaLeft !== null && !done && (
          <div>
            <dt>Respond within</dt>
            <dd className={slaLeft <= 4 ? 'is-urgent' : undefined}>{slaLeft > 0 ? time.duration(slaLeft) : 'Overdue'}</dd>
          </div>
        )}
        {cost !== 0 && (
          <div>
            <dt>Cost so far</dt>
            <dd>{fmtMoney(cost)}</dd>
          </div>
        )}
      </dl>
      <button className={`btn${mine && !done ? ' btn--primary' : ''}`} onClick={onReview}>
        {mine && !done ? 'Review and decide' : 'See the cause'}
      </button>
    </article>
  )
}

function GlanceTile({ label, value, note, tone, onClick }: { label: string; value: string; note: string; tone?: 'cause' | 'ripple'; onClick: () => void }) {
  return (
    <button role="listitem" className={`glance__tile${tone ? ` glance__tile--${tone}` : ''}`} onClick={onClick}>
      <span className="glance__label">{label}</span>
      <span className="glance__value">{value}</span>
      <span className="glance__note">{note}</span>
    </button>
  )
}

function headline(i: Incident): string {
  const t = i.evidence.target
  return `${t.name} ${verbFor(t.direction)} ${fmtPct(t.change_pct).replace(/^[+−]/, '')}`
}

function rootIdOf(i: Incident, g: Graph | null): string | null {
  const rc = i.evidence.root_cause
  if (!rc || !rc.visible || !g) return null
  return g.nodes.find((n) => n.name === rc.name)?.id ?? null
}

function deptStates(active: Incident[], g: Graph, org: OrgNode[]): Record<string, DeptState> {
  const out: Record<string, DeptState> = {}
  const nameOf = (id: string) => org.find((o) => o.id === id)?.name ?? id
  for (const i of active) {
    const rootId = rootIdOf(i, g)
    const rootOrg = rootId ? g.nodes.find((n) => n.id === rootId)?.org_node : undefined
    if (rootOrg) out[rootOrg] = { kind: 'source', text: `Source of the ${i.evidence.target.name.toLowerCase()} problem` }
    for (const m of i.metrics) {
      const unit = g.nodes.find((n) => n.id === m.id)?.org_node
      if (!unit || unit === rootOrg || out[unit]) continue
      const from = rootOrg ? nameOf(rootOrg) : i.evidence.outside_scope?.unit
      out[unit] = { kind: 'affected', text: from ? `Affected by a problem in ${from}` : 'Affected by a problem upstream' }
    }
  }
  return out
}

function summary(active: Incident[], g: Graph | null, scope: string): string {
  if (!active.length) return `Everything in ${scope} is running normally. Nothing needs a decision right now.`
  const first = active[0]
  const t = first.evidence.target
  const rootId = rootIdOf(first, g)
  const rootOrg = rootId ? g?.nodes.find((n) => n.id === rootId)?.org_name : first.evidence.outside_scope?.unit
  const lead = active.length === 1 ? 'One problem is open.' : `${active.length} problems are open.`
  const where = rootOrg ? `, and it traces back to ${rootOrg}` : ''
  return `${lead} ${t.name} ${verbFor(t.direction)} ${fmtPct(t.change_pct).replace(/^[+−]/, '')}${where}.`
}

function listJoin(xs: string[]): string {
  return xs.length <= 1 ? (xs[0] ?? '') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`
}