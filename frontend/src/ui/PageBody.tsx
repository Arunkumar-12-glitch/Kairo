import type { ReactNode } from 'react'

import styles from './PageBody.module.css'

/** The content area below the band: aligned to the band's gutters and maximum width. */
export function PageBody({ children }: { children: ReactNode }) {
  return <div className={styles.body}>{children}</div>
}
