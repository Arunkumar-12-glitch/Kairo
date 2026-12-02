import { useEffect, useRef, useState } from 'react'
import { api, type Me } from '../api'
import { businessClock } from '../format'
import { firstName, titleOf } from '../people'

export type View = 'overview' | 'map' | 'audit'

type Props = {
  me: Me
  view: View
  onView: (v: View) => void
  canAudit: boolean
  connected: boolean
  tick: number
  onViewAs: (userId: string | null) => void
  onSignOut: () => void
}

const SCENARIO_LABEL: Record<string, string> = {
  supplier_delay: 'Supplier delay',
  line_jam: 'Production line jam',
  marketing_cut: 'Marketing budget cut',
}

const TABS: { id: View; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'map', label: 'Cause map' },
  { id: 'audit', label: 'Audit log' },
]

export function TopBar({ me, view, onView, canAudit, connected, tick, onViewAs, onSignOut }: Props) {
  const [users, setUsers] = useState<{ id: string; name: string }[]>([])
  const [scenarios, setScenarios] = useState<string[]>([])
  const [simOpen, setSimOpen] = useState(false)
  const [simMsg, setSimMsg] = useState<string | null>(null)
  const simRef = useRef<HTMLDivElement>(null)
  const admin = me.is_admin && !me.acting_as

  useEffect(() => {
    if (!me.is_admin) return
    api.users().then(setUsers).catch(() => setUsers([]))
    api.scenarios().then(setScenarios).catch(() => setScenarios([]))
  }, [me.is_admin])

  useEffect(() => {
    if (!simOpen) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !simRef.current?.contains(e.target as globalThis.Node)) setSimOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [simOpen])

  async function inject(s: string) {
    setSimOpen(false)
    try {
      await api.inject(s)
      setSimMsg(`${SCENARIO_LABEL[s] ?? s} started. Watch the graph.`)
    } catch (e) {
      setSimMsg(String(e))
    }
    window.setTimeout(() => setSimMsg(null), 4000)
  }

  return (
    <>
      <header className="topbar">
        <div className="brand">
          <span className="brand__mark" aria-hidden>
            <svg viewBox="0 0 32 32" width="22" height="22">
              <path d="M7 22 L13.5 14 L18.5 18 L25 9" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="25" cy="9" r="2.8" className="brand__dot" />
            </svg>
          </span>
          <span className="brand__name">Kairo</span>
        </div>

        <nav className="tabs" aria-label="Main">
          {TABS.filter((t) => t.id !== 'audit' || canAudit).map((t) => (
            <button key={t.id} className={`tab${view === t.id ? ' is-current' : ''}`} aria-current={view === t.id ? 'page' : undefined} onClick={() => onView(t.id)}>
              {t.label}
            </button>
          ))}
        </nav>

        <div className="topbar__right">
          <span
            className={`live${connected ? '' : ' live--off'}`}
            title={connected ? 'Live demo data: one business hour passes every second' : 'Reconnecting to live data'}
          >
            <span className="live__dot" aria-hidden />
            {connected ? (tick >= 0 ? businessClock(tick).label : 'Live') : 'Reconnecting'}
          </span>

          {admin && scenarios.length > 0 && (
            <div className="menu" ref={simRef}>
              <button className="btn btn--quiet" aria-expanded={simOpen} aria-haspopup="menu" onClick={() => setSimOpen((o) => !o)}>
                Simulate
              </button>
              {simOpen && (
                <div className="menu__list" role="menu">
                  <p className="menu__hint">Inject a fault into the demo data</p>
                  {scenarios.map((s) => (
                    <button key={s} role="menuitem" className="menu__item" onClick={() => inject(s)}>
                      {SCENARIO_LABEL[s] ?? s}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {me.is_admin && (
            <label className="viewas">
              <span className="viewas__label">View as</span>
              <select
                value={users.find((u) => u.name === me.acting_as)?.id ?? ''}
                onChange={(e) => onViewAs(e.target.value || null)}
              >
                <option value="">Myself</option>
                {users
                  .filter((u) => u.id !== me.id)
                  .map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
              </select>
            </label>
          )}

          <div className="user">
            <span className="user__name">
              {firstName(me.name)} <span className="user__title">{titleOf(me.name)}</span>
            </span>
            <button className="link" onClick={onSignOut}>Sign out</button>
          </div>
        </div>
      </header>

      {me.acting_as && (
        <div className="modebar" role="status">
          <span>
            Viewing as <strong>{me.acting_as}</strong>. You see exactly what they see, and nothing can be changed.
          </span>
          <button className="modebar__exit" onClick={() => onViewAs(null)}>Exit view</button>
        </div>
      )}
      {simMsg && <div className="toast" role="status">{simMsg}</div>}
    </>
  )
}
