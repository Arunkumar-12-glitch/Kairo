import { Link, useMatchRoute } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import styles from './Tabs.module.css'

export interface TabItem {
  to: string
  label: string
  meta?: ReactNode
  /** For tabs that differ only by search params (filters). */
  search?: Record<string, unknown>
  /** Overrides route matching, e.g. for search-param tabs. */
  current?: boolean
}

/** Tabs that are links, shown along the bottom of the PageHeader. Each tab is a URL, so the back button works. */
export function Tabs({ label, items }: { label: string; items: TabItem[] }) {
  const match = useMatchRoute()
  return (
    <nav aria-label={label} className={styles.tabs}>
      {items.map((t) => {
        const current = t.current ?? Boolean(match({ to: t.to }))
        return (
          <Link key={`${t.to}${JSON.stringify(t.search ?? {})}`} to={t.to} search={t.search} className={styles.tab}
            aria-current={current ? 'page' : undefined}>
            {t.label}
            {t.meta !== undefined && <span className={`num ${styles.meta}`}>{t.meta}</span>}
          </Link>
        )
      })}
    </nav>
  )
}
