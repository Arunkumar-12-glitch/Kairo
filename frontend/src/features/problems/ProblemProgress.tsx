// Where a problem is in its life, and whose move it is next: Open → Acknowledged → Action approved → Resolved.
import type { Problem } from '../../api/queries'
import styles from './ProblemProgress.module.css'

const STEPS = [
  { status: 'open', label: 'Opened' },
  { status: 'acknowledged', label: 'Acknowledged' },
  { status: 'actioned', label: 'Action approved' },
  { status: 'resolved', label: 'Resolved' },
] as const

const NEXT: Record<NonNullable<Problem['next_action']>, string> = {
  acknowledge: 'acknowledge it, to say the owning team is on it',
  approve: 'approve the suggested action, or resolve it another way',
  resolve: 'mark it resolved once the metric is back in its normal range',
}

export function ProblemProgress({ p }: { p: Problem }) {
  const at = STEPS.findIndex((s) => s.status === p.status)
  const who = p.can_act ? 'You' : p.owner?.name ?? 'The owning department'
  return (
    <div className={styles.wrap}>
      <ol className={styles.steps} aria-label="Progress">
        {STEPS.map((s, i) => (
          <li key={s.status} className={i < at ? styles.done : i === at ? styles.current : undefined}
            aria-current={i === at ? 'step' : undefined}>
            <span className={styles.dot} aria-hidden="true" />
            <span className={styles.label}>{s.label}</span>
          </li>
        ))}
      </ol>
      {p.next_action && p.status !== 'resolved' && (
        <p className={styles.next}>Next: <strong>{who}</strong> {p.can_act ? 'can ' : 'should '}{NEXT[p.next_action]}.</p>
      )}
    </div>
  )
}
