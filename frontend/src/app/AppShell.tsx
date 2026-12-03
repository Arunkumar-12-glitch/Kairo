import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, Outlet, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { Button as AriaButton, Dialog, Modal, ModalOverlay } from 'react-aria-components'

import { api, call } from '../api/client'
import { type Session, useSession } from '../api/session'
import { type ColorModePreference, colorModePreference, setColorModePreference } from '../theme/colorMode'
import { Avatar, Icon, Menu, MenuItem, MenuSection } from '../ui'
import styles from './AppShell.module.css'

interface NavEntry {
  label: string
  to: '/p/$slug'
  params: { slug: string }
}

/** Screens appear here as their slices land, and only for people who hold a permission inside them. */
function navEntries(_session: Session): NavEntry[] {
  return [{ label: 'Overview', to: '/p/$slug', params: { slug: 'overview' } }]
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
          <Link to={e.to} params={e.params} onClick={onNavigate} activeProps={{ 'aria-current': 'page' }}>
            {e.label}
          </Link>
        </li>
      ))}
    </ul>
  )
}

export function AppShell() {
  const session = useSession()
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
