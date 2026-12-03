import type { ReactNode } from 'react'

import styles from './FieldHeader.module.css'

export interface FieldStat {
  label: string
  value: string
  change?: string
}

interface Props {
  title: ReactNode
  context?: ReactNode // date, breadcrumb: the line above the title
  description?: ReactNode
  stats?: FieldStat[]
  actions?: ReactNode
  /** "headline" for overview-style screens that state the company's position; "title" for everything else. */
  size?: 'headline' | 'title'
  /** Below the title and stats, still on the band: the route trace of the problem the headline is about. */
  children?: ReactNode
}

/** The top of every screen inside the company-colour band, joined to the navigation bar above it.
 *  Holds the screen's single h1. */
export function FieldHeader({ title, context, description, stats, actions, size = 'title', children }: Props) {
  return (
    <header className={`${styles.field} ${size === 'headline' ? styles.headline : styles.titled}`}>
      <div className={styles.inner}>
        <div className={styles.row}>
          <div className={styles.text}>
            {context && <p className={styles.context}>{context}</p>}
            <h1 className={styles.title}>{title}</h1>
            {description && <p className={styles.description}>{description}</p>}
          </div>
          {actions && <div className={styles.actions}>{actions}</div>}
        </div>
        {stats && stats.length > 0 && (
          <dl className={styles.stats}>
            {stats.map((s) => (
              <div key={s.label} className={styles.stat}>
                <dt>{s.label}</dt>
                <dd>
                  <span className="num">{s.value}</span>
                  {s.change && <span className={`num ${styles.change}`}>{s.change}</span>}
                </dd>
              </div>
            ))}
          </dl>
        )}
        {children && <div className={styles.extra}>{children}</div>}
      </div>
    </header>
  )
}

/** Inverted figure inside a headline: "Repeat orders are down <Mark>9%</Mark>". */
export function Mark({ children }: { children: ReactNode }) {
  return <span className={`num ${styles.mark}`}>{children}</span>
}
