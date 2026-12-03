// The trace (design-system §7.3), drawn as a route: how a change travelled from its cause (red station) through
// the metrics it reached (amber stations) to the one someone noticed (filled amber). Horizontal when there is
// room, vertical in narrow containers (container query). Lags are printed at every station, so the drawing is
// never the only carrier of the information.
import styles from './Trace.module.css'

export type TraceRole = 'cause' | 'affected' | 'noticed' | 'hidden'

export interface TraceStep {
  id: string
  role: TraceRole
  metric: string // for hidden steps: "A metric in Procurement"
  department: string
  change?: string // "+2.5 h", "−12%"
  when?: string // "Mon 09:00 · started", "3 h later"
}

const ROLE_LABEL: Record<TraceRole, string> = {
  cause: 'Cause',
  affected: 'Affected',
  noticed: 'Noticed',
  hidden: 'Outside your view',
}

interface Props {
  steps: TraceStep[]
  label: string
  /** "field" draws the route on the company-colour band. */
  tone?: 'page' | 'field'
}

export function Trace({ steps, label, tone = 'page' }: Props) {
  return (
    <div className={`${styles.frame} ${tone === 'field' ? styles.field : ''}`}>
      <ol className={styles.route} aria-label={label} style={{ ['--stations' as string]: steps.length }}>
        {steps.map((step) => (
          <li key={step.id} className={`${styles.station} ${styles[step.role]}`}>
            <span className={styles.track} aria-hidden="true" />
            <span className={styles.stop} aria-hidden="true" />
            <div className={styles.text}>
              {step.when && <p className={styles.when}>{step.when}</p>}
              <p className={styles.metric}>
                <span className="visually-hidden">{ROLE_LABEL[step.role]}: </span>
                {step.metric}
              </p>
              <p className={styles.unit}>{step.department}</p>
              {step.change && <p className={`num ${styles.change}`}>{step.change}</p>}
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}
