import { useQuery } from '@tanstack/react-query'
import { Link, getRouteApi } from '@tanstack/react-router'
import { useState } from 'react'

import { ApiError, api, call } from '../../api/client'
import { linksQuery, metricQuery, seriesQuery } from '../../api/queries'
import { ProblemList } from '../problems/ProblemList'
import { SeriesChart } from './SeriesChart'
import { formatValue } from '../../lib/format'
import { KpiRow, PageHeader, PageBody, Panel, Skeleton } from '../../ui'
import { GLOSSARY } from '../../lib/glossary'
import styles from './Metric.module.css'

const route = getRouteApi('/app/data/metrics/$id')

const RANGES = [
  { steps: 48, label: '2 days' },
  { steps: 168, label: 'Week' },
  { steps: 672, label: '4 weeks' },
]

const STATUS = { normal: 'In normal range', cause: 'A problem started here', affected: 'Affected by a problem', no_data: 'No data yet' }

export function Metric() {
  const { id } = route.useParams()
  const [steps, setSteps] = useState(168)
  const metric = useQuery(metricQuery(id))
  const series = useQuery(seriesQuery(id, steps))
  const links = useQuery(linksQuery)
  const problems = useQuery({
    queryKey: ['problems', 'metric', id],
    queryFn: () => call(api.GET('/api/v1/metrics/{metric_id}/problems', { params: { path: { metric_id: id } } })),
  })
  if (metric.error instanceof ApiError && metric.error.status === 404) {
    return <><PageHeader title="This metric isn't available" description="It doesn't exist, or it belongs to a department outside your view." /><PageBody><Link to="/data">Back to data</Link></PageBody></>
  }
  const m = metric.data
  if (!m) return <><PageHeader title={<Skeleton height={32} width="40%" />} /><PageBody><Skeleton height={240} /></PageBody></>
  const drivers = links.data?.filter((l) => l.effect.id === m.id && l.status === 'approved') ?? []
  const drives = links.data?.filter((l) => l.cause.id === m.id && l.status === 'approved') ?? []
  const gran = m.granularity_seconds >= 86400 ? 'daily' : m.granularity_seconds >= 3600 ? 'hourly' : `every ${m.granularity_seconds / 60} min`
  return (
    <>
      <PageHeader
        breadcrumb={<><Link to="/data">Metrics</Link> / {m.unit_name}</>}
        title={m.name}
        description={m.description || undefined}
      />
      <PageBody>
        <KpiRow label="Metric summary" items={[
          { label: 'Latest', value: formatValue(m.last_value, m.unit) },
          { label: 'Status', value: STATUS[m.status], help: GLOSSARY.normalRange },
          { label: 'Readings', value: gran },
        ]} />
        <div className={styles.stack}>
          <Panel id="history" title="History"
            meta={
              <div role="radiogroup" aria-label="Range" className={styles.ranges}>
                {RANGES.map((r) => (
                  <button key={r.steps} type="button" role="radio" aria-checked={steps === r.steps} onClick={() => setSteps(r.steps)}
                    className={styles.range}>{r.label}</button>
                ))}
              </div>
            }>
            <div className={styles.chart}>
              {series.data ? <SeriesChart points={series.data.points} unit={m.unit} label={`${m.name}, ${RANGES.find((r) => r.steps === steps)?.label}`}
                tone={m.status === 'cause' ? 'cause' : 'affected'} /> : <Skeleton height={240} />}
            </div>
          </Panel>
          <div className={styles.cols}>
            <Panel id="connections" title="Connections">
              <dl className={styles.conns}>
                <dt>Driven by</dt>
                <dd>{drivers.length ? drivers.map((l) => <span key={l.id}>{l.cause.id && l.cause.visible ? <Link to="/data/metrics/$id" params={{ id: l.cause.id }}>{l.cause.name}</Link> : l.cause.name} <span className={styles.dim}>({l.cause.unit_name})</span></span>) : 'Nothing confirmed'}</dd>
                <dt>Drives</dt>
                <dd>{drives.length ? drives.map((l) => <span key={l.id}>{l.effect.id && l.effect.visible ? <Link to="/data/metrics/$id" params={{ id: l.effect.id }}>{l.effect.name}</Link> : l.effect.name} <span className={styles.dim}>({l.effect.unit_name})</span></span>) : 'Nothing confirmed'}</dd>
              </dl>
              <p className={styles.dim}><Link to="/map">Open the cause map</Link></p>
            </Panel>
            <Panel id="problems" title="Problems involving it">
              {problems.data ? <ProblemList rows={problems.data} empty="None so far." /> : <Skeleton height={60} />}
            </Panel>
          </div>
        </div>
      </PageBody>
    </>
  )
}
