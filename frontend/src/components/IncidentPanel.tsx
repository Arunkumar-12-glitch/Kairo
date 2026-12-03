import { useState } from 'react'
import { api, ApiError, type Incident } from '../api'
import { fmtMoney, fmtPct, verbFor } from '../format'
import { useTime } from '../workspace'

type Props = {
  incidents: Incident[]
  selectedId: string | null
  onSelect: (id: string) => void
  tick: number
  readOnly: boolean
  onUpdated: (inc: Incident) => void
  canSimulate?: boolean
  onCompare?: (id: string) => void
  onLinks?: () => void
  tracing?: boolean // false while no link is confirmed: changes are spotted but causes cannot be traced
}

const STATUS_LABEL: Record<Incident['status'], string> = {
  open: 'Open',
  acknowledged: 'Acknowledged',
  actioned: 'Action approved',
  resolved: 'Resolved',
}

export function IncidentPanel({ incidents, selectedId, onSelect, tick, readOnly, onUpdated, canSimulate, onCompare, onLinks, tracing = true }: Props) {
  const active = incidents.filter((i) => i.status !== 'resolved')
  const inc = incidents.find((i) => i.id === selectedId) ?? active[0] ?? null

  if (!inc) {
    return (
      <aside className="panel panel--empty" aria-label="Incidents">
        <h2 className="empty__title">Nothing needs attention</h2>
        <p className="empty__body">
          Every metric you can see is within its normal range. When something moves, the cause and the suggested action appear
          here.
        </p>
        {!tracing && (
          <p className="empty__hint">
            No links between your metrics are confirmed yet, so Kairo can spot a change but not trace its cause.{' '}
            {onLinks && <button className="link" onClick={onLinks}>Review suggested links</button>}
          </p>
        )}
        {canSimulate && <p className="empty__hint">To see it work, choose Simulate and inject a fault.</p>}
      </aside>
    )
  }

  return (
    <aside className="panel" aria-label="Incident">
      {active.length > 1 && (
        <nav className="inbox" aria-label="Open incidents">
          {active.map((i) => (
            <button key={i.id} className={`inbox__item${i.id === inc.id ? ' is-current' : ''}`} onClick={() => onSelect(i.id)}>
              <span className="inbox__name">{i.evidence.target.name}</span>
              <span className="inbox__delta">{fmtPct(i.evidence.target.change_pct)}</span>
            </button>
          ))}
        </nav>
      )}
      <IncidentDetail key={inc.id} inc={inc} tick={tick} readOnly={readOnly} onUpdated={onUpdated} />
      {onCompare && (
        <div className="compare-cta">
          <button className="btn btn--wide" onClick={() => onCompare(inc.id)}>
            Compare what each person sees
          </button>
        </div>
      )}
    </aside>
  )
}

function IncidentDetail({ inc, tick, readOnly, onUpdated }: { inc: Incident; tick: number; readOnly: boolean; onUpdated: (i: Incident) => void }) {
  const ev = inc.evidence
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const time = useTime()
  const age = Math.max(0, tick - inc.opened_tick)
  const slaLeft = inc.sla_due_tick !== null ? inc.sla_due_tick - tick : null
  const done = inc.status === 'actioned' || inc.status === 'resolved'

  async function run(fn: () => Promise<Incident>) {
    setBusy(true)
    setError(null)
    try {
      onUpdated(await fn())
    } catch (e) {
      setError(e instanceof ApiError && e.status === 403 ? 'You can view this incident but not act on it.' : String(e))
    } finally {
      setBusy(false)
    }
  }

  async function sendFeedback(v: 'correct' | 'wrong') {
    try {
      await api.feedback(inc.id, v)
      setFeedback(v === 'correct' ? 'Thanks. Marked as correct.' : 'Thanks. Marked as wrong; this helps tune the map.')
    } catch (e) {
      setFeedback(String(e))
    }
  }

  return (
    <div className="incident">
      <header className="incident__head">
        <div className="incident__meta">
          <span className={`status status--${inc.status}`}>{STATUS_LABEL[inc.status]}</span>
          <span>Opened {time.duration(age)} ago</span>
          {inc.escalations > 0 && <span className="incident__esc">Escalated</span>}
        </div>
        <h2 className="incident__title">
          {ev.target.name} {verbFor(ev.target.direction)} {fmtPct(ev.target.change_pct).replace(/^[+−]/, '')}
        </h2>
      </header>

      <p className="narrative">{inc.narrative}</p>

      <section className="block" aria-labelledby="chain-h">
        <h3 id="chain-h" className="block__title">
          How it spread
          <span className={`confidence confidence--${ev.confidence.toLowerCase()}`}>{ev.confidence} confidence</span>
        </h3>
        <ol className="chain">
          {ev.chain.map((step, i) => {
            const isRoot = i === 0 && ev.root_cause !== null
            const m = inc.metrics.find((x) => x.name === step)
            const hidden = step.startsWith('a metric in ') // redacted by the backend for this viewer
            return (
              <li key={`${step}-${i}`} className={`chain__step${isRoot ? ' chain__step--root' : ''}${hidden ? ' chain__step--hidden' : ''}`}>
                <span className="chain__name">{step}</span>
                {m && <span className="chain__delta">{fmtPct(m.delta_pct)}</span>}
              </li>
            )
          })}
        </ol>
      </section>

      {ev.contributions.length > 0 && (
        <section className="block" aria-labelledby="contrib-h">
          <h3 id="contrib-h" className="block__title">What explains the change</h3>
          <ul className="bars">
            {ev.contributions.map((c, i) => (
              <li key={c.name} className="bar">
                <span className="bar__label">{c.name}</span>
                <span className="bar__track">
                  <span className={`bar__fill${i === 0 ? ' bar__fill--top' : ''}`} style={{ width: `${Math.min(100, c.share_pct)}%` }} />
                </span>
                <span className="bar__pct">{c.share_pct}%</span>
              </li>
            ))}
            {ev.unexplained_pct > 0 && (
              <li className="bar bar--muted">
                <span className="bar__label">Not explained by confirmed links</span>
                <span className="bar__track">
                  <span className="bar__fill bar__fill--muted" style={{ width: `${Math.min(100, ev.unexplained_pct)}%` }} />
                </span>
                <span className="bar__pct">{ev.unexplained_pct}%</span>
              </li>
            )}
          </ul>
        </section>
      )}

      <section className="action" aria-labelledby="action-h">
        <h3 id="action-h" className="block__title">Recommended action</h3>
        {inc.action ? (
          <p className="action__text">{inc.action.text}</p>
        ) : (
          <p className="action__text action__text--muted">
            {ev.outside_scope
              ? `The cause sits in ${ev.outside_scope.unit}, outside your view. ${inc.owner ? `${inc.owner.user.replace(/\s*\(.*\)$/, '')} there has been told.` : ''}`
              : ev.root_cause
                ? 'No playbook matches this cause yet.'
                : 'No upstream cause was found along the confirmed links.'}
          </p>
        )}
        <dl className="facts">
          {inc.owner && (
            <div>
              <dt>Owner</dt>
              <dd>{inc.owner.user.replace(/\s*\(.*\)$/, '')}, {inc.owner.org_node}</dd>
            </div>
          )}
          {slaLeft !== null && !done && (
            <div>
              <dt>Respond within</dt>
              <dd className={slaLeft <= 4 ? 'is-urgent' : undefined}>{slaLeft > 0 ? time.duration(slaLeft) : 'Overdue'}</dd>
            </div>
          )}
          {inc.action && inc.action.est_impact_per_tick !== 0 && (
            <div>
              <dt>Cost so far</dt>
              <dd>{fmtMoney(inc.action.est_impact_per_tick * Math.max(1, age))}</dd>
            </div>
          )}
        </dl>
        {!readOnly && inc.action && !done && (
          <div className="action__buttons">
            <button className="btn btn--primary" disabled={busy} onClick={() => run(() => api.approve(inc.id))}>
              Approve action
            </button>
            {inc.status === 'open' && (
              <button className="btn" disabled={busy} onClick={() => run(() => api.ack(inc.id))}>
                Acknowledge
              </button>
            )}
          </div>
        )}
        {done && <p className="action__done">Action approved. Logged in the audit trail.</p>}
        {readOnly && !done && <p className="action__note">Read-only while viewing as someone else.</p>}
        {error && <p className="action__error" role="alert">{error}</p>}
      </section>

      <footer className="verdict">
        {feedback ? (
          <span>{feedback}</span>
        ) : (
          <>
            <span>Was this cause right?</span>
            <button className="link" onClick={() => sendFeedback('correct')}>Yes</button>
            <button className="link" onClick={() => sendFeedback('wrong')}>No</button>
          </>
        )}
      </footer>
    </div>
  )
}
