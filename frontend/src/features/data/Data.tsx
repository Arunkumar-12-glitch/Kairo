// Data: the metrics Kairo watches, grouped by department. Later tabs (connections, sources, import, models)
// hang off the same screen.
import { useQuery } from '@tanstack/react-query'
import { Link, Outlet, useMatchRoute } from '@tanstack/react-router'

import { type MetricRow, metricsQuery } from '../api/queries'
import { can, useSession } from '../api/session'
import { formatValue } from '../domain/format'
import { FieldHeader, PageBody, Section, Skeleton } from '../ui'
import styles from './Data.module.css'

const STATUS = { normal: 'Normal', cause: 'Cause', affected: 'Affected', no_data: 'No data' }

export function MetricsTab() {
  const metrics = useQuery(metricsQuery)
  if (!metrics.data) return <Skeleton height={240} />
  const groups = new Map<string, MetricRow[]>()
  for (const m of metrics.data) groups.set(m.unit_name, [...(groups.get(m.unit_name) ?? []), m])
  if (groups.size === 0) return <p className={styles.muted}>No metrics yet. Import a CSV or connect a source to add some.</p>
  return (
    <div className={styles.groups}>
      {[...groups.entries()].map(([unit, rows]) => (
        <Section key={unit} id={`u-${rows[0].org_unit_id}`} title={unit} meta={`${rows.length}`}>
          <table className={styles.table}>
            <thead><tr><th scope="col">Metric</th><th scope="col">Latest</th><th scope="col">Status</th><th scope="col">Readings</th></tr></thead>
            <tbody>
              {rows.map((m) => (
                <tr key={m.id}>
                  <td><Link to="/data/metrics/$id" params={{ id: m.id }}>{m.name}</Link>{m.kind === 'model' && <span className={styles.tag}>Model</span>}</td>
                  <td className="num">{formatValue(m.last_value, m.unit)}</td>
                  <td><span className={`${styles.status} ${styles[m.status]}`}>{STATUS[m.status]}</span></td>
                  <td>{m.granularity_seconds >= 86400 ? 'Daily' : m.granularity_seconds >= 3600 ? 'Hourly' : `${m.granularity_seconds / 60} min`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      ))}
    </div>
  )
}

interface DataTab { to: string; label: string; permission?: string }

const DATA_TABS: DataTab[] = [
  { to: '/data', label: 'Metrics' },
]

export function Data() {
  const session = useSession()
  const match = useMatchRoute()
  const tabs = DATA_TABS.filter((t) => !t.permission || can(session, t.permission))
  return (
    <>
      <FieldHeader title="Data" description="The metrics Kairo watches, where their readings come from, and the models that predict them." />
      <PageBody>
        {tabs.length > 1 && (
          <nav aria-label="Data" className={styles.tabs}>
            {tabs.map((t) => (
              <Link key={t.to} to={t.to} className={styles.tab}
                aria-current={match({ to: t.to, fuzzy: false }) ? 'page' : undefined}>{t.label}</Link>
            ))}
          </nav>
        )}
        <Outlet />
      </PageBody>
    </>
  )
}
