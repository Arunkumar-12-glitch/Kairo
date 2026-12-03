import type { ReactNode } from 'react'

import styles from './PageHeader.module.css'

interface Props {
  title: string
  description?: ReactNode
  actions?: ReactNode
  size?: 'display' | 'title'
}

/** The screen's single h1, an optional one-line description and the screen's actions. */
export function PageHeader({ title, description, actions, size = 'title' }: Props) {
  return (
    <header className={styles.header}>
      <div className={styles.text}>
        <h1 className={size === 'display' ? styles.display : styles.title}>{title}</h1>
        {description && <p className={styles.description}>{description}</p>}
      </div>
      {actions && <div className={styles.actions}>{actions}</div>}
    </header>
  )
}
