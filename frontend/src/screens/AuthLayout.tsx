import type { ReactNode } from 'react'

import { Trace } from '../domain/Trace'
import { EXAMPLE_TRACE } from '../domain/exampleTrace'
import { Wordmark } from '../ui'
import styles from './AuthLayout.module.css'

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.layout}>
      <div className={styles.band}>
        <Wordmark />
        <div className={styles.story}>
          <p className={styles.headline}>Know what changed, why, and who should act.</p>
          <p className={styles.lead}>
            Kairo watches your company's numbers, traces a change back to where it started, and brings it to the
            team that can fix it.
          </p>
          <figure className={styles.example}>
            <figcaption className={styles.caption}>Example: why repeat orders fell this week</figcaption>
            <Trace steps={EXAMPLE_TRACE} tone="field" label="Example trace from carrier delay to repeat orders" />
          </figure>
        </div>
      </div>
      <main className={styles.formColumn}>
        <div className={styles.form}>{children}</div>
      </main>
    </div>
  )
}
