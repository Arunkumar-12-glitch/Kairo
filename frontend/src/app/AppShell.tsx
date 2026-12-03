import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, Outlet, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { Button as AriaButton, Dialog, Modal, ModalOverlay } from 'react-aria-components'

import { api, call } from '../api/client'
import { type Session, useSession } from '../api/session'
import { type ColorModePreference, colorModePreference, setColorModePreference } from '../theme/colorMode'
import { Avatar, Icon, Menu, MenuItem, MenuSection } from '../ui'
import styles from './AppShell.module.css'

function TenantMark({ session }: { session: Session }) {
  const name = session.branding.display_name
  return (
    <div className={styles.tenant}>
      <span className={styles.tenantMark} aria-hidden="true">{name.trim().charAt(0).toUpperCase()}</span>
      <span className={styles.tenantName}>{name}</span>
    </div>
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
      header={
        <>
          <p className={styles.menuName}>{session.user.name}</p>
          <p className={styles.menuMeta}>{session.user.email}</p>
        </>
      }
      trigger={
        <AriaButton className={styles.userButton}>
          <Avatar id={session.user.id} name={session.user.name} />
          <span className={styles.userText}>
            <span className={styles.userName}>{session.user.name}</span>
            {session.user.title && <span className={styles.userTitle}>{session.user.title}</span>}
          </span>
          <Icon name="chevronDown" size={16} className={styles.userChevron} />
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

function Navigation({ session, onNavigate }: { session: Session; onNavigate?: () => void }) {
  return (
    <div className={styles.sidebarInner}>
      <TenantMark session={session} />
      <nav aria-label="Main" className={styles.nav}>
        <ul role="list" className={styles.navList}>
          <li>
            <Link to="/p/$slug" params={{ slug: 'overview' }} className={styles.navItem} onClick={onNavigate}
              activeProps={{ 'aria-current': 'page' }}>
              <Icon name="home" size={18} />
              Overview
            </Link>
          </li>
        </ul>
      </nav>
      <div className={styles.sidebarFooter}>
        <UserMenu session={session} />
      </div>
    </div>
  )
}

export function AppShell() {
  const session = useSession()
  const [drawerOpen, setDrawerOpen] = useState(false)
  return (
    <div className={styles.shell}>
      <a href="#main" className={styles.skip}>Skip to content</a>
      <aside className={styles.sidebar}>
        <Navigation session={session} />
      </aside>
      <header className={styles.topbar}>
        <AriaButton className={styles.menuButton} onPress={() => setDrawerOpen(true)} aria-label="Open navigation">
          <Icon name="menu" />
        </AriaButton>
        <TenantMark session={session} />
      </header>
      <ModalOverlay isOpen={drawerOpen} onOpenChange={setDrawerOpen} isDismissable className={styles.drawerOverlay}>
        <Modal className={styles.drawer}>
          <Dialog aria-label="Navigation" className={styles.drawerDialog}>
            <AriaButton className={styles.drawerClose} onPress={() => setDrawerOpen(false)} aria-label="Close navigation">
              <Icon name="close" />
            </AriaButton>
            <Navigation session={session} onNavigate={() => setDrawerOpen(false)} />
          </Dialog>
        </Modal>
      </ModalOverlay>
      <main id="main" className={styles.main} tabIndex={-1}>
        <div className={styles.content}>
          <Outlet />
        </div>
      </main>
    </div>
  )
}
