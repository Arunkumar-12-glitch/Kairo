import type { ReactNode } from 'react'

import styles from './StatusBadge.module.css'

export type StatusTone = 'cause' | 'affected' | 'good' | 'neutral' | 'brand'

/** A small label for a state. Text always names the state, so colour is never the only signal. */
export function StatusBadge({ tone, children }: { tone: StatusTone; children: ReactNode }) {
  return <span className={`${styles.badge} ${styles[tone]}`}>{children}</span>
}
