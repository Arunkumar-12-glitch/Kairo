import { InfoTip } from './InfoTip'
import styles from './KpiRow.module.css'

export interface Kpi {
  label: string
  value: string
  /** "+4.2%", "−3 vs normal": shown small, next to the value. */
  change?: string
  /** Optional short line under the value. */
  note?: string
  /** A plain-language explanation of the label (lib/glossary). */
  help?: string
}

/** Up to four key figures in one strip (frontend-architecture.md §3). */
export function KpiRow({ items, label }: { items: Kpi[]; label: string }) {
  return (
    <dl className={styles.row} aria-label={label} style={{ ['--kpis' as string]: items.length }}>
      {items.map((k) => (
        <div key={k.label} className={styles.kpi}>
          <dt className={styles.label}>{k.label}{k.help && <InfoTip label={k.label}>{k.help}</InfoTip>}</dt>
          <dd className={styles.value}>
            <span className="num">{k.value}</span>
            {k.change && <span className={`num ${styles.change}`}>{k.change}</span>}
          </dd>
          {k.note && <dd className={styles.note}>{k.note}</dd>}
        </div>
      ))}
    </dl>
  )
}
