import type { ReactNode } from 'react'

import styles from './PageBody.module.css'

/** The content area under the page header: the grey plane, aligned to the header's gutters and width. */
export function PageBody({ children }: { children: ReactNode }) {
  return <div className={styles.body}>{children}</div>
}
