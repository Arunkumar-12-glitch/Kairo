import type { ReactNode } from 'react'

import styles from './Section.module.css'

interface Props {
  id: string
  title: string
  meta?: ReactNode // right side of the label row: a count or one link
  children: ReactNode
}

/** A titled region of a screen: wide label, a heavy rule, then content. Sections are not cards. */
export function Section({ id, title, meta, children }: Props) {
  return (
    <section className={styles.section} aria-labelledby={id}>
      <div className={styles.label}>
        <h2 id={id} className={styles.title}>{title}</h2>
        {meta && <div className={styles.meta}>{meta}</div>}
      </div>
      <div className={styles.body}>{children}</div>
    </section>
  )
}
