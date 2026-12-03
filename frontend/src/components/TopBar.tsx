import { useEffect, useRef, useState } from 'react'
import { api, type Account, type Me } from '../api'
import { firstName, titleOf } from '../people'
import { useTime, useWorkspace } from '../workspace'

export type View = 'overview' | 'map' | 'links' | 'clients' | 'audit'

type NavItem = { id: View; label: string; icon: string }

// Simple 20px line icons, drawn as one path each.
const ICON: Record<View, string> = {
  overview: 'M3 10.5 10 4l7 6.5V17H12v-4H8v4H3z',
  map: 'M5 5.5a2 2 0 1 0 0 .1M15 14.5a2 2 0 1 0 0 .1M7 5.5h3.5a2 2 0 0 1 2 2v5a2 2 0 0 0 2 2',
  links: 'M8.5 11.5a3 3 0 0 0 4.2 0l2.6-2.6a3 3 0 0 0-4.2-4.2l-.9.9M11.5 8.5a3 3 0 0 0-4.2 0l-2.6 2.6a3 3 0 0 0 4.2 4.2l.9-.9',
  clients: 'M3 7h14v10H3zM7 7V4.5h6V7M3 11.5h14',
  audit: 'M5 2.5h7l3.5 3.5v11.5H5zM12 2.5V6h3.5M8 10h5M8 13h5',
}

type Props = {
  me: Me
  connected: boolean
  finished: boolean
  tick: number
  onViewAs: (userId: string | null) => void
  onSignOut: () => void
}

type SidebarProps = { view: View; onView: (v: View) => void; canAudit: boolean; openCount: number }

export function Sidebar({ view, onView, canAudit, openCount }: SidebarProps) {
  const { info } = useWorkspace()
  const items: NavItem[] = [
    { id: 'overview', label: 'Overview', icon: ICON.overview },
    { id: 'map', label: 'Cause map', icon: ICON.map },
    { id: 'links', label: 'Connections', icon: ICON.links },
    ...(info?.has_clients ? [{ id: 'clients' as View, label: 'Clients', icon: ICON.clients }] : []),
    ...(canAudit ? [{ id: 'audit' as View, label: 'Audit log', icon: ICON.audit }] : []),
  ]
  const badge = (id: View) =>
    id === 'overview' && openCount > 0 ? (
      <span className="nav__badge" aria-label={`${openCount} open problems`}>{openCount}</span>
    ) : id === 'links' && info && info.pending_links > 0 ? (
      <span className="nav__badge nav__badge--act" aria-label={`${info.pending_links} links to confirm`}>{info.pending_links}</span>
    ) : null
  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand__mark" aria-hidden>
          <svg viewBox="0 0 32 32" width="22" height="22">
            <path d="M7 22 L13.5 14 L18.5 18 L25 9" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx="25" cy="9" r="2.8" className="brand__dot" />
          </svg>
        </span>
        <span className="brand__name">Kairo</span>
      </div>
      {info && (
        <div className="sidebar__ws" title={info.description}>
          <span className="sidebar__company">{info.name}</span>
          <span className="sidebar__sector">{info.kind === 'upload' ? 'Your data' : info.sector}</span>
        </div>
      )}
      <nav className="nav" aria-label="Main">
        {items.map((it) => (
          <button
            key={it.id}
            className={`nav__item${view === it.id ? ' is-current' : ''}`}
            aria-current={view === it.id ? 'page' : undefined}
            onClick={() => onView(it.id)}
          >
            <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden>
              <path d={it.icon} fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>{it.label}</span>
            {badge(it.id)}
          </button>
        ))}
      </nav>
    </aside>
  )
}

export function TopBar({ me, connected, finished, tick, onViewAs, onSignOut }: Props) {
  const [users, setUsers] = useState<Account[]>([])
  const { info, refresh } = useWorkspace()
  const time = useTime()
  const scenarios = info?.scenarios ?? []
  const paused = !!info?.paused
  const [simOpen, setSimOpen] = useState(false)
  const [simMsg, setSimMsg] = useState<string | null>(null)
  const simRef = useRef<HTMLDivElement>(null)
  const admin = me.is_admin && !me.acting_as

  useEffect(() => {
    if (!me.is_admin) return
    api.users().then(setUsers).catch(() => setUsers([]))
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

  async function inject(s: { id: string; label: string }) {
    setSimOpen(false)
    try {
      await api.inject(s.id)
      setSimMsg(`${s.label} started. A problem should open within a few hours of business time.`)
    } catch (e) {
      setSimMsg(String(e))
    }
    window.setTimeout(() => setSimMsg(null), 4500)
  }

  return (
    <>
      <header className="topbar">
        <span
          className={`live${connected ? '' : ' live--off'}`}
          title={
            !connected ? 'Reconnecting to live data'
              : finished ? 'The uploaded data has been replayed to its last row'
              : info?.simulated ? 'Simulated data: one business hour passes every second'
              : 'Replaying your data: one reading every second'
          }
        >
          <span className="live__dot" aria-hidden />
          {connected ? (tick >= 0 ? time.clock(tick) : 'Live') : 'Reconnecting'}
        </span>
        {finished && <span className="topbar__note">End of your data</span>}
        {paused && !finished && <span className="topbar__note">Paused before the replay</span>}

        <div className="topbar__right">
          {admin && paused && (
            <button
              className="btn btn--primary"
              title="Play the rest of your data one reading per second, as if it were arriving live"
              onClick={() => api.startReplay().then(refresh).catch((e) => setSimMsg(String(e)))}
            >
              Start replay
            </button>
          )}
          {admin && scenarios.length > 0 && (
            <div className="menu" ref={simRef}>
              <button className="btn btn--quiet" aria-expanded={simOpen} aria-haspopup="menu" onClick={() => setSimOpen((o) => !o)}>
                Simulate
              </button>
              {simOpen && (
                <div className="menu__list" role="menu">
                  <p className="menu__hint">Inject a fault into the demo data</p>
                  {scenarios.map((s) => (
                    <button key={s.id} role="menuitem" className="menu__item" onClick={() => inject(s)}>
                      {s.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {me.is_admin && (
            <label className="viewas">
              <span className="viewas__label">View as</span>
              <select value={users.find((u) => u.name === me.acting_as)?.id ?? ''} onChange={(e) => onViewAs(e.target.value || null)}>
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
