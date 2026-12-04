import type { ReactNode } from 'react'

import { InfoTip } from './InfoTip'
import styles from './Panel.module.css'

interface Props {
  id: string
  title: string
  /** Right side of the header: one link or a count. */
  meta?: ReactNode
  /** "flush" lets a table or list run edge to edge; default pads the content. */
  body?: 'padded' | 'flush'
  /** A plain-language explanation of what the panel shows (lib/glossary). */
  help?: string
  children: ReactNode
}

/** A titled white panel on the page plane (frontend-architecture.md §3). */
export function Panel({ id, title, meta, body = 'padded', help, children }: Props) {
  return (
    <section className={styles.panel} aria-labelledby={id}>
      <div className={styles.head}>
        <h2 id={id} className={styles.title}>{title}{help && <InfoTip label={title}>{help}</InfoTip>}</h2>
        {meta && <div className={styles.meta}>{meta}</div>}
      </div>
      <div className={body === 'flush' ? styles.flush : styles.padded}>{children}</div>
    </section>
  )
}

/** Panels side by side: "wide" is 2:1, "even" is 1:1. Stacks below 960 px. */
export function PanelGrid({ layout = 'even', children }: { layout?: 'wide' | 'even'; children: ReactNode }) {
  return <div className={`${styles.grid} ${styles[layout]}`}>{children}</div>
}
