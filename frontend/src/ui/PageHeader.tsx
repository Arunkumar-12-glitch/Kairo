import type { ReactNode } from 'react'

import styles from './PageHeader.module.css'

interface Props {
  title: ReactNode
  /** Detail pages only: the way back to the list ("People", "Problems"). */
  breadcrumb?: ReactNode
  description?: ReactNode
  /** At most one primary button. */
  actions?: ReactNode
  /** Tabs along the bottom edge of the header (ui/Tabs). */
  tabs?: ReactNode
  /** A ScopeNote: whose data this page shows. */
  scope?: ReactNode
}

/** The top of every screen (frontend-architecture.md §3). Holds the screen's single h1. */
export function PageHeader({ title, breadcrumb, description, actions, tabs, scope }: Props) {
  return (
    <header className={`${styles.header} ${tabs ? styles.withTabs : ''}`}>
      <div className={styles.inner}>
        {breadcrumb && <p className={styles.breadcrumb}>{breadcrumb}</p>}
        <div className={styles.row}>
          <div className={styles.text}>
            <h1 className={styles.title}>{title}</h1>
            {description && <p className={styles.description}>{description}</p>}
            {scope}
          </div>
          {actions && <div className={styles.actions}>{actions}</div>}
        </div>
        {tabs}
      </div>
    </header>
  )
}
