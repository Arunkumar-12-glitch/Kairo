import type { ReactNode } from 'react'

import { Wordmark } from '../../ui'
import styles from './AuthLayout.module.css'

/** Sign-in, sign-up, invitation and reset screens: one centred form on the page plane. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.layout}>
      <div className={styles.brand}><Wordmark /></div>
      <main className={styles.card}>{children}</main>
      <p className={styles.foot}>Kairo shows what changed in your company's numbers, why, and who should act.</p>
    </div>
  )
}
