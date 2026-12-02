import { useEffect, useState } from 'react'
import { api, type ComparedView, type OrgNode } from '../api'
import { fmtPct, verbFor } from '../format'
import { firstName, hueFor, titleOf } from '../people'
import { Avatar } from './Avatar'

type Props = { incidentId: string; org: OrgNode[]; onClose: () => void }

/**
 * The same problem as two people see it. This is the product's core promise made visible: one
 * analysis, explained separately to each person from only what they are allowed to see.
 */
export function CompareView({ incidentId, org, onClose }: Props) {
  const [rows, setRows] = useState<ComparedView[] | null>(null)
  const [leads, setLeads] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [left, setLeft] = useState('')
  const [right, setRight] = useState('')

  useEffect(() => {
    api
      .compare(incidentId)
      .then((rs) => {
        setRows(rs)
        // Default to the starkest contrast: someone who can act on the cause, beside someone who sees
        // the problem but not its cause (else anyone who sees less).
        const actor = rs.find((r) => r.can_act && r.incident?.evidence.root_cause?.visible) ?? rs.find((r) => r.visible) ?? rs[0]
        const blind =
          rs.find((r) => r.visible && r.incident?.evidence.outside_scope && !r.can_act) ??
          rs.find((r) => r.user.id !== actor?.user.id && r.visible) ??
          rs.find((r) => r.user.id !== actor?.user.id)
        setLeft(actor?.user.id ?? '')
        setRight(blind?.user.id ?? actor?.user.id ?? '')
      })
      .catch((e) => setError(String(e)))
    api
      .users()
      .then((us) => setLeads(Object.fromEntries(us.filter((u) => u.grants[0]).map((u) => [u.id, u.grants[0].org_node]))))
      .catch(() => undefined)
  }, [incidentId])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  const pick = (id: string) => rows?.find((r) => r.user.id === id) ?? null

  return (
    <div className="compare" role="dialog" aria-modal="true" aria-labelledby="compare-h">
      <div className="compare__inner">
        <header className="compare__head">
          <div>
            <h2 id="compare-h" className="compare__title">Same problem, two people</h2>
            <p className="compare__lede">
              Kairo runs one analysis, then explains it to each person using only what they are allowed to see.
            </p>
          </div>
          <button className="btn" onClick={onClose}>Close</button>
        </header>
        {error && <p className="form__error" role="alert">{error}</p>}
        {rows && (
          <div className="compare__cols">
            {[
              [left, setLeft],
              [right, setRight],
            ].map(([id, set], i) => (
              <Column
                key={i}
                row={pick(id as string)}
                rows={rows}
                org={org}
                leads={leads}
                onPick={set as (id: string) => void}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function Column({ row, rows, org, leads, onPick }: { row: ComparedView | null; rows: ComparedView[]; org: OrgNode[]; leads: Record<string, string>; onPick: (id: string) => void }) {
  if (!row) return null
  const unitId = leads[row.user.id]
  const hue = unitId ? hueFor(unitId, org) : '#4a5562'
  const inc = row.incident
  const ev = inc?.evidence
  return (
    <section className="ccol" aria-label={`What ${firstName(row.user.name)} sees`}>
      <div className="ccol__who">
        <Avatar name={row.user.name} hue={hue} size={36} />
        <div>
          <label className="ccol__pick">
            <span className="visually-hidden">Person</span>
            <select value={row.user.id} onChange={(e) => onPick(e.target.value)}>
              {rows.map((r) => (
                <option key={r.user.id} value={r.user.id}>
                  {firstName(r.user.name)}, {titleOf(r.user.name)}
                </option>
              ))}
            </select>
          </label>
          <span className="ccol__scope">Sees {org.find((o) => o.id === unitId)?.name ?? 'their own unit'}</span>
        </div>
      </div>

      {!row.visible || !inc || !ev ? (
        <div className="ccol__none">
          <p className="ccol__none-title">Not told about this problem</p>
          <p>None of the affected metrics are in {firstName(row.user.name)}’s part of the organisation, so it never reaches them.</p>
        </div>
      ) : (
        <>
          <h3 className="ccol__headline">
            {ev.target.name} {verbFor(ev.target.direction)} {fmtPct(ev.target.change_pct).replace(/^[+−]/, '')}
          </h3>
          <p className="narrative">{inc.narrative}</p>
          <dl className="ccol__facts">
            <div>
              <dt>Cause</dt>
              <dd className={ev.root_cause?.visible ? 'is-cause' : undefined}>
                {ev.root_cause?.visible
                  ? `${ev.root_cause.name} (${fmtPct(ev.root_cause.change_pct ?? 0)})`
                  : ev.outside_scope
                    ? `Hidden: it is in ${ev.outside_scope.unit}`
                    : 'Not found'}
              </dd>
            </div>
            <div>
              <dt>Steps shown</dt>
              <dd>{ev.chain.filter((s) => !s.startsWith('a metric in ')).length} of {ev.chain.length}</dd>
            </div>
            <div>
              <dt>Recommended action</dt>
              <dd>{inc.action ? 'Shown' : 'Not shown'}</dd>
            </div>
            <div>
              <dt>Can approve it</dt>
              <dd>{row.can_act ? 'Yes' : 'No'}</dd>
            </div>
          </dl>
        </>
      )}
    </section>
  )
}
