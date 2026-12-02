import { useEffect, useState } from 'react'
import { api, type AuditEntry } from '../api'

const VERB: Record<string, string> = {
  'platform.bootstrap': 'Platform started',
  'sim.inject': 'Demo fault injected',
  'incident.opened': 'Incident opened',
  'incident.assigned': 'Owner assigned',
  'incident.merged': 'Merged into another incident',
  'incident.auto_resolved': 'Resolved automatically',
  'incident.explained': 'Cause identified',
  'incident.escalated': 'Escalated',
  'incident.acknowledged': 'Acknowledged',
  'incident.action_approved': 'Action approved',
  'incident.resolved': 'Resolved',
  'incident.feedback': 'Feedback given',
  'view_as.start': 'Started viewing as',
  'view_as.end': 'Stopped viewing as',
}

export function AuditView() {
  const [data, setData] = useState<{ intact: boolean; entries: AuditEntry[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [names, setNames] = useState<Record<string, string>>({})

  useEffect(() => {
    api.users().then((us) => setNames(Object.fromEntries(us.map((u) => [u.id, u.name.replace(/\s*\(.*\)$/, '')])))).catch(() => {})
  }, [])
  const who = (id: string) => (id === 'system' ? 'Kairo' : names[id] ?? id)

  useEffect(() => {
    const load = () => api.audit().then(setData).catch((e) => setError(String(e)))
    load()
    const t = window.setInterval(load, 5000)
    return () => window.clearInterval(t)
  }, [])

  if (error) return <main className="audit"><p className="form__error">{error}</p></main>
  if (!data) return <main className="audit" aria-busy="true" />

  const rows = [...data.entries].reverse()
  return (
    <main className="audit">
      <header className="audit__head">
        <h1 className="audit__title">Audit log</h1>
        <p className={`integrity${data.intact ? '' : ' integrity--broken'}`}>
          {data.intact
            ? `All ${data.entries.length} entries verified. Each entry is chained to the one before, so edits would show.`
            : 'The hash chain is broken: an entry was changed or removed.'}
        </p>
      </header>
      {rows.length === 0 ? (
        <p className="audit__empty">Nothing has happened yet. Incidents, approvals and View-As sessions are recorded here.</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th scope="col">#</th>
              <th scope="col">Time</th>
              <th scope="col">Who</th>
              <th scope="col">What</th>
              <th scope="col">On</th>
              <th scope="col">Hash</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.id}>
                <td className="num">{e.id}</td>
                <td className="num">{new Date(e.ts * 1000).toLocaleTimeString()}</td>
                <td>
                  {who(e.actor_id)}
                  {e.acting_as_id && <span className="muted"> as {who(e.acting_as_id)}</span>}
                </td>
                <td>{VERB[e.verb] ?? e.verb}</td>
                <td className="muted">{e.object_type === 'user' ? who(e.object_id) : e.object_id}</td>
                <td className="hash" title={e.hash}>{e.hash.slice(0, 10)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  )
}
