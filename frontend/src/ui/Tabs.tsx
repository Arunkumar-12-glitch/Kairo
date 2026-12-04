import { Link, useMatchRoute } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import styles from './TabNav.module.css'

export interface TabItem {
  to: string
  label: string
  meta?: ReactNode
}

/** Tabs that are links: each tab is a URL, so it can be bookmarked and the back button works. */
export function TabNav({ label, items }: { label: string; items: TabItem[] }) {
  const match = useMatchRoute()
  return (
    <nav aria-label={label} className={styles.tabs}>
      {items.map((t) => (
        <Link key={t.to} to={t.to} className={styles.tab} aria-current={match({ to: t.to }) ? 'page' : undefined}>
          {t.label}
          {t.meta !== undefined && <span className={`num ${styles.meta}`}>{t.meta}</span>}
        </Link>
      ))}
    </nav>
  )
}
