// Problems as rows: what moved, where it started, who owns it, and whether it waits on the reader.
import { Link } from '@tanstack/react-router'

import type { ProblemRow } from '../../api/queries'
import { ago } from '../../lib/format'
import { StatusBadge, type StatusTone } from '../../ui'
import styles from './ProblemList.module.css'

const STATUS: Record<ProblemRow['status'], [string, StatusTone]> = {
  open: ['Open', 'affected'],
  acknowledged: ['Acknowledged', 'neutral'],
  actioned: ['Action approved', 'brand'],
  resolved: ['Resolved', 'good'],
}

export function StatusPill({ status }: { status: ProblemRow['status'] }) {
  const [label, tone] = STATUS[status]
  return <StatusBadge tone={tone}>{label}</StatusBadge>
}

interface Props {
  rows: ProblemRow[]
  /** Data time: simulated time in a sandbox. */
  now?: Date
  empty: string
}

export function ProblemList({ rows, now, empty }: Props) {
  if (rows.length === 0) return <p className={styles.empty}>{empty}</p>
  return (
    <ul role="list" className={styles.list}>
      {rows.map((p) => (
        <li key={p.id} className={styles.row}>
          <span className={`num ${styles.number}`}>#{p.number}</span>
          <div className={styles.main}>
            <Link to="/problems/$id" params={{ id: p.id }} className={styles.title}>{p.title}</Link>
            <p className={styles.meta}>
              {p.cause && (
                <span className={styles.cause}>
                  {p.cause.visible ? `Started in ${p.cause.name}, ${p.cause.unit_name}` : `Started in ${p.cause.unit_name}`}
                </span>
              )}
              <span>Opened {ago(p.opened_at, now)}</span>
              {p.owner?.name && <span>Owner: {p.owner.name}</span>}
            </p>
          </div>
          <div className={styles.side}>
            {p.needs_you && p.status !== 'resolved' && <span className={styles.you}>Needs you</span>}
            <StatusPill status={p.status} />
          </div>
        </li>
      ))}
    </ul>
  )
}
