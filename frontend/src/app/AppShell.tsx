import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Outlet, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { Button as AriaButton, Dialog, Modal, ModalOverlay } from 'react-aria-components'

import { api, call } from '../api/client'
import { useLiveUpdates } from '../api/live'
import { sandboxQuery } from '../api/queries'
import { type Session, can, refreshSession, useSession } from '../api/session'
import { dateTime } from '../domain/format'
import { SPEED_LABEL, useSandboxControls } from '../domain/sandbox'
import { type ColorModePreference, colorModePreference, setColorModePreference } from '../theme/colorMode'
import { Avatar, Icon, Menu, MenuItem, MenuSection } from '../ui'
import styles from './AppShell.module.css'

interface NavEntry {
  label: string
  to: string
  params?: Record<string, string>
}

/** Screens appear only for people who hold a permission inside them. */
function navEntries(session: Session): NavEntry[] {
  const entries: NavEntry[] = [{ label: 'Overview', to: '/p/$slug', params: { slug: 'overview' } }]
  if (can(session, 'problems.view')) entries.push({ label: 'Problems', to: '/problems' })
  if (can(session, 'metrics.view')) entries.push({ label: 'Cause map', to: '/map' }, { label: 'Data', to: '/data' })
  if (can(session, 'org.view')) entries.push({ label: 'People', to: '/people' })
  if (session.tenant.mode === 'sandbox') entries.push({ label: 'Sandbox', to: '/sandbox' })
  return entries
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
        <span>Simulated data · <span className="num">{dateTime(f.sim_now)}</span></span>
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
    <span className={styles.tenant}>
      <span className={styles.tenantMark} aria-hidden="true">{name.trim().charAt(0).toUpperCase()}</span>
      <span className={styles.tenantName}>{name}</span>
    </span>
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
      placement="bottom end"
      header={
        <>
          <p className={styles.menuName}>{session.user.name}</p>
          <p className={styles.menuMeta}>{session.user.email}</p>
        </>
      }
      trigger={
        <AriaButton className={styles.userButton} aria-label={`Account: ${session.user.name}`}>
          <Avatar id={session.user.id} name={session.user.name} />
          <span className={styles.userName}>{session.user.name}</span>
          <Icon name="chevronDown" size={16} />
        </AriaButton>
      }
    >
      <MenuSection
        title="Colour"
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

function NavLinks({ session, className, onNavigate }: { session: Session; className: string; onNavigate?: () => void }) {
  return (
    <ul role="list" className={className}>
      {navEntries(session).map((e) => (
        <li key={e.label}>
          <Link to={e.to} params={e.params} onClick={onNavigate} activeProps={{ 'aria-current': 'page' }}
            activeOptions={{ exact: e.to === '/p/$slug' }}>
            {e.label}
          </Link>
        </li>
      ))}
    </ul>
  )
}

export function AppShell() {
  const session = useSession()
  const live = useLiveUpdates()
  const [drawerOpen, setDrawerOpen] = useState(false)
  return (
    <div className={styles.shell}>
      <a href="#main" className={styles.skip}>Skip to content</a>
      <header className={styles.bar}>
        <div className={styles.barInner}>
          <AriaButton className={styles.menuButton} onPress={() => setDrawerOpen(true)} aria-label="Open navigation">
            <Icon name="menu" />
          </AriaButton>
          <Link to="/p/$slug" params={{ slug: 'overview' }} className={styles.home}>
            <TenantMark session={session} />
          </Link>
          <nav aria-label="Main" className={styles.nav}>
            <NavLinks session={session} className={styles.navList} />
          </nav>
          <div className={styles.account}>
            <UserMenu session={session} />
          </div>
        </div>
      </header>
      <ViewAsBar session={session} />
      {session.tenant.mode === 'sandbox' && <SandboxBar session={session} />}
      {live === 'reconnecting' && (
        <div className={styles.offline} role="status">Reconnecting… What you see may be out of date.</div>
      )}
      <ModalOverlay isOpen={drawerOpen} onOpenChange={setDrawerOpen} isDismissable className={styles.drawerOverlay}>
        <Modal className={styles.drawer}>
          <Dialog aria-label="Navigation" className={styles.drawerDialog}>
            <div className={styles.drawerHead}>
              <TenantMark session={session} />
              <AriaButton className={styles.menuButton} onPress={() => setDrawerOpen(false)} aria-label="Close navigation">
                <Icon name="close" />
              </AriaButton>
            </div>
            <nav aria-label="Main">
              <NavLinks session={session} className={styles.drawerList} onNavigate={() => setDrawerOpen(false)} />
            </nav>
          </Dialog>
        </Modal>
      </ModalOverlay>
      <main id="main" className={styles.main} tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  )
}
