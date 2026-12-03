// The trace (design-system §7.3): how a change travelled from its cause to the number someone noticed.
// The one place Kairo uses colour expressively. Segment height follows the lag, clamped to 24–72 px, and the lag
// is always printed, so the drawing is never the only carrier of the information.
import styles from './Trace.module.css'

export type TraceRole = 'cause' | 'affected' | 'noticed' | 'hidden'

export interface TraceStep {
  id: string
  role: TraceRole
  metric: string // for hidden steps: "A metric in Procurement"
  department: string
  change?: string // "+2.5 h vs normal", "−12% vs normal"
  lagFromPrevious?: string // "2 h later"
  lagHours?: number
}

const ROLE_LABEL: Record<TraceRole, string> = {
  cause: 'Cause',
  affected: 'Affected',
  noticed: 'Noticed',
  hidden: 'Outside your view',
}

const segmentHeight = (hours = 1) => Math.min(72, Math.max(24, 16 + hours * 8))

export function Trace({ steps, label }: { steps: TraceStep[]; label: string }) {
  return (
    <ol className={styles.trace} aria-label={label}>
      {steps.map((step, i) => (
        <li key={step.id} className={`${styles.step} ${styles[step.role]}`}>
          {i > 0 && (
            <div className={styles.segment} style={{ height: segmentHeight(step.lagHours) }}>
              <span className={styles.spine} aria-hidden="true" />
              {step.lagFromPrevious && <span className={styles.lag}>{step.lagFromPrevious}</span>}
            </div>
          )}
          <div className={styles.node}>
            <span className={styles.dot} aria-hidden="true" />
            <div className={styles.body}>
              <p className={styles.metric}>
                <span className="visually-hidden">{ROLE_LABEL[step.role]}: </span>
                {step.metric}
              </p>
              <p className={styles.meta}>
                {step.department}
                {step.change && (
                  <>
                    <span aria-hidden="true"> · </span>
                    <span className={`num ${styles.change}`}>{step.change}</span>
                  </>
                )}
              </p>
            </div>
          </div>
        </li>
      ))}
    </ol>
  )
}
