// Data: the metrics Kairo watches, grouped by department. Later tabs (connections, sources, import, models)
// hang off the same screen.
import { useQuery } from '@tanstack/react-query'
import { Link, Outlet, useMatchRoute } from '@tanstack/react-router'

import { type MetricRow, metricsQuery } from '../../api/queries'
import { can, useSession } from '../../api/session'
import { formatValue } from '../../lib/format'
import { PageBody, PageHeader, Panel, ScopeNote, Skeleton, StatusBadge, Table, Tabs } from '../../ui'
import { GLOSSARY } from '../../lib/glossary'
import styles from './Data.module.css'

const STATUS = {
  normal: ['Normal', 'good'], cause: ['Cause', 'cause'], affected: ['Affected', 'affected'], no_data: ['No data', 'neutral'],
} as const

export function MetricsTab() {
  const metrics = useQuery(metricsQuery)
  if (!metrics.data) return <Skeleton height={240} />
  const groups = new Map<string, MetricRow[]>()
  for (const m of metrics.data) groups.set(m.unit_name, [...(groups.get(m.unit_name) ?? []), m])
  if (groups.size === 0) return <p className={styles.muted}>No metrics yet. Import a CSV or connect a source to add some.</p>
  return (
    <div className={styles.groups}>
      {[...groups.entries()].map(([unit, rows]) => (
        <Panel key={unit} id={`u-${rows[0].org_unit_id}`} title={unit} meta={`${rows.length} ${rows.length === 1 ? 'metric' : 'metrics'}`}>
          <Table className={styles.metrics}>
            <thead><tr><th scope="col">Metric</th><th scope="col">Latest</th><th scope="col">Status</th><th scope="col">Readings</th></tr></thead>
            <tbody>
              {rows.map((m) => (
                <tr key={m.id}>
                  <td><Link to="/data/metrics/$id" params={{ id: m.id }}>{m.name}</Link>{m.kind === 'model' && <span className={styles.tag}>Model</span>}</td>
                  <td className="num">{formatValue(m.last_value, m.unit)}</td>
                  <td><StatusBadge tone={STATUS[m.status][1]}>{STATUS[m.status][0]}</StatusBadge></td>
                  <td>{m.granularity_seconds >= 86400 ? 'Daily' : m.granularity_seconds >= 3600 ? 'Hourly' : `${m.granularity_seconds / 60} min`}</td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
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
      <PageHeader
        title="Metrics"
        scope={<ScopeNote scope={session.scope} explain={GLOSSARY.scope} />}
        description="What Kairo watches, the department that owns each metric, and its normal range."
        tabs={tabs.length > 1 ? <Tabs label="Data" items={tabs.map((t) => ({ to: t.to, label: t.label, current: Boolean(match({ to: t.to, fuzzy: false })) }))} /> : undefined}
      />
      <PageBody>
        <Outlet />
      </PageBody>
    </>
  )
}
