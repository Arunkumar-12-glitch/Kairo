import type { ReactNode } from 'react'

import { Trace, type TraceStep } from '../domain/Trace'
import { Wordmark } from '../ui'
import styles from './AuthLayout.module.css'

// A worked example of the product's job, drawn with the real trace component and labelled as an example.
const EXAMPLE: TraceStep[] = [
  { id: 'carrier', role: 'cause', metric: 'Carrier delay', department: 'Fulfilment', change: '+2.5 h vs normal' },
  { id: 'late', role: 'affected', metric: 'Late deliveries', department: 'Fulfilment', change: '+31%',
    lagFromPrevious: 'same hour', lagHours: 0 },
  { id: 'tickets', role: 'affected', metric: 'Support tickets', department: 'Customer Care', change: '+48%',
    lagFromPrevious: '3 h later', lagHours: 3 },
  { id: 'repeat', role: 'noticed', metric: 'Repeat orders', department: 'Web & Product', change: '−9%',
    lagFromPrevious: '1 day later', lagHours: 24 },
]

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.layout}>
      <main className={styles.formColumn}>
        <div className={styles.brand}>
          <Wordmark />
        </div>
        <div className={styles.form}>{children}</div>
      </main>
      <aside className={styles.story} aria-label="What Kairo does">
        <div className={styles.storyInner}>
          <h2 className={styles.storyTitle}>Know what changed, why, and who should act.</h2>
          <p className={styles.storyText}>
            Kairo watches your company's numbers, traces a change back to where it started, and brings it to the
            team that can fix it.
          </p>
          <figure className={styles.example}>
            <figcaption className={styles.exampleCaption}>Example: why repeat orders fell this week</figcaption>
            <Trace steps={EXAMPLE} label="Example trace from carrier delay to repeat orders" />
          </figure>
        </div>
      </aside>
    </div>
  )
}
