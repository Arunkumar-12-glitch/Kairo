import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Outlet, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { Button as AriaButton, Dialog, Modal, ModalOverlay } from 'react-aria-components'

import { api, call } from '../api/client'
import { useLiveUpdates } from '../api/live'
import { sandboxQuery } from '../api/queries'
import { type Session, can, refreshSession, useSession } from '../api/session'
import { dateTime } from '../lib/format'
import { SPEED_LABEL, useSandboxControls } from '../features/sandbox/useSandboxControls'
import { type ColorModePreference, colorModePreference, setColorModePreference } from '../theme/colorMode'
import { Avatar, Icon, Menu, MenuItem, MenuSection } from '../ui'
import type { IconName } from '../ui/Icon'
import styles from './AppShell.module.css'

interface NavEntry {
  label: string
  icon: IconName
  to: string
  params?: Record<string, string>
}

interface NavGroup {
  label: string
  entries: NavEntry[]
}

/** Links grouped by job (frontend-architecture.md §2); a screen appears only if the person holds a permission in it. */
function navGroups(session: Session): NavGroup[] {
  const monitor: NavEntry[] = [{ label: 'Overview', icon: 'grid', to: '/p/$slug', params: { slug: 'overview' } }]
  if (can(session, 'problems.view')) monitor.push({ label: 'Problems', icon: 'alert', to: '/problems' })
  if (can(session, 'metrics.view')) monitor.push({ label: 'Cause map', icon: 'map', to: '/map' })
  const data: NavEntry[] = []
  if (can(session, 'metrics.view')) data.push({ label: 'Metrics', icon: 'chart', to: '/data' })
  if (session.tenant.mode === 'sandbox') data.push({ label: 'Sandbox', icon: 'clock', to: '/sandbox' })
  const org: NavEntry[] = []
  if (can(session, 'org.view')) org.push({ label: 'People', icon: 'users', to: '/people' })
  return [
    { label: 'Monitor', entries: monitor },
    { label: 'Data', entries: data },
    { label: 'Organisation', entries: org },
  ].filter((g) => g.entries.length > 0)
}

/** While an admin views as someone, every screen says so and offers the way back (design §5, view-as). */
function ViewAsBar({ session }: { session: Session }) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const stop = useMutation({
    mutationFn: () => call(api.DELETE('/api/v1/auth/view-as')),
    onSuccess: async () => {
      const who = session.viewing_as?.id
      await refreshSession(queryClient)
      await queryClient.resetQueries({ predicate: (q) => q.queryKey[0] !== 'session' })
      if (who) await navigate({ to: '/people/$id', params: { id: who } })
    },
  })
  if (!session.viewing_as) return null
  return (
    <div className={styles.viewAs} role="region" aria-label="Viewing as">
      <div className={styles.sandboxInner}>
        <span>You're seeing Kairo as <strong>{session.viewing_as.name}</strong>. Nothing can be changed.</span>
        <span className={styles.sandboxActions}>
          <button type="button" className={styles.sandboxButton} onClick={() => stop.mutate()} disabled={stop.isPending}>
            Stop viewing as {session.viewing_as.name.split(' ')[0]}
          </button>
        </span>
      </div>
    </div>
  )
}

/** A thin strip under the bar in sandbox companies: simulated time and the clock, from every screen. */
function SandboxBar({ session }: { session: Session }) {
  const sb = useQuery(sandboxQuery)
  const { feed } = useSandboxControls()
  const f = sb.data?.feed
  if (!f) return null
  const running = f.status === 'running'
  return (
    <div className={styles.sandbox} role="region" aria-label="Sandbox clock">
      <div className={styles.sandboxInner}>
        <span className={styles.sandboxTag}>Sandbox</span>
        <span>Simulated time <span className="num">{dateTime(f.sim_now)}</span></span>
        <span className={styles.sandboxState}>{running ? `Running, ${SPEED_LABEL[String(f.speed)]?.toLowerCase() ?? `${f.speed}×`}` : 'Paused'}</span>
        <span className={styles.sandboxActions}>
          {can(session, 'sandbox.control') && (
            <button type="button" className={styles.sandboxButton} disabled={feed.isPending}
              onClick={() => feed.mutate({ status: running ? 'paused' : 'running' })}>
              {running ? 'Pause' : 'Start'}
            </button>
          )}
          <Link to="/sandbox" className={styles.sandboxLink}>Controls</Link>
        </span>
      </div>
    </div>
  )
}

function TenantMark({ session }: { session: Session }) {
  const name = session.branding.display_name
  return (
    <Link to="/p/$slug" params={{ slug: 'overview' }} className={styles.tenant}>
      <span className={styles.tenantMark} aria-hidden="true">{name.trim().charAt(0).toUpperCase()}</span>
      <span className={styles.tenantName}>{name}</span>
    </Link>
  )
}

const MODES: { value: ColorModePreference; label: string }[] = [
  { value: 'system', label: 'Match system' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
]

function UserMenu({ session }: { session: Session }) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [mode, setMode] = useState(colorModePreference())
  const logout = useMutation({
    mutationFn: () => call(api.POST('/api/v1/auth/logout')),
    onSettled: async () => {
      queryClient.clear()
      await navigate({ to: '/', replace: true })
    },
  })
  return (
    <Menu
      label="Account"
      placement="top start"
      trigger={
        <AriaButton className={styles.userButton} aria-label={`Account: ${session.user.name}`}>
          <Avatar id={session.user.id} name={session.user.name} />
          <span className={styles.userText}>
            <span className={styles.userName}>{session.user.name}</span>
            <span className={styles.userEmail}>{session.user.email}</span>
          </span>
          <Icon name="chevronDown" size={16} />
        </AriaButton>
      }
    >
      <MenuSection
        title="Theme"
        selectionMode="single"
        selectedKeys={[mode]}
        onSelectionChange={(keys) => {
          const next = [...keys][0] as ColorModePreference | undefined
          if (next) { setColorModePreference(next); setMode(next) }
        }}
      >
        {MODES.map((m) => (
          <MenuItem key={m.value} id={m.value} textValue={m.label}>
            {({ isSelected }) => (
              <>
                <span className={styles.menuCheck}>{isSelected && <Icon name="check" size={16} />}</span>
                <span>{m.label}</span>
              </>
            )}
          </MenuItem>
        ))}
      </MenuSection>
      <MenuItem id="sign-out" onAction={() => logout.mutate()}>
        <span className={styles.menuCheck}><Icon name="signOut" size={16} /></span>
        <span>Sign out</span>
      </MenuItem>
    </Menu>
  )
}

function Sidebar({ session, onNavigate }: { session: Session; onNavigate?: () => void }) {
  return (
    <div className={styles.sidebarInner}>
      <div className={styles.sidebarHead}><TenantMark session={session} /></div>
      <nav aria-label="Main" className={styles.nav}>
        {navGroups(session).map((g) => (
          <div key={g.label} className={styles.group}>
            <p className={styles.groupLabel}>{g.label}</p>
            <ul role="list">
              {g.entries.map((e) => (
                <li key={e.label}>
                  <Link to={e.to} params={e.params} onClick={onNavigate} className={styles.navLink}
                    activeProps={{ 'aria-current': 'page' }} activeOptions={{ exact: e.to === '/p/$slug' }}>
                    <Icon name={e.icon} size={18} />
                    {e.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className={styles.sidebarFoot}><UserMenu session={session} /></div>
    </div>
  )
}

export function AppShell() {
  const session = useSession()
  const live = useLiveUpdates()
  const [drawerOpen, setDrawerOpen] = useState(false)
  return (
    <div className={styles.shell}>
      <a href="#main" className={styles.skip}>Skip to content</a>
      <aside className={styles.sidebar}><Sidebar session={session} /></aside>
      <div className={styles.column}>
        <header className={styles.topbar}>
          <AriaButton className={styles.menuButton} onPress={() => setDrawerOpen(true)} aria-label="Open navigation">
            <Icon name="menu" />
          </AriaButton>
          <TenantMark session={session} />
        </header>
        <ViewAsBar session={session} />
        {session.tenant.mode === 'sandbox' && <SandboxBar session={session} />}
        {live === 'reconnecting' && (
          <div className={styles.offline} role="status">Reconnecting… What you see may be out of date.</div>
        )}
        <main id="main" className={styles.main} tabIndex={-1}>
          <Outlet />
        </main>
      </div>
      <ModalOverlay isOpen={drawerOpen} onOpenChange={setDrawerOpen} isDismissable className={styles.drawerOverlay}>
        <Modal className={styles.drawer}>
          <Dialog aria-label="Navigation" className={styles.drawerDialog}>
            <AriaButton className={styles.drawerClose} onPress={() => setDrawerOpen(false)} aria-label="Close navigation">
              <Icon name="close" />
            </AriaButton>
            <Sidebar session={session} onNavigate={() => setDrawerOpen(false)} />
          </Dialog>
        </Modal>
      </ModalOverlay>
    </div>
  )
}
