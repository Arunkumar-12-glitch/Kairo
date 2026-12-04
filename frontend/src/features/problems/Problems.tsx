import { useQuery } from '@tanstack/react-query'
import { Link, getRouteApi } from '@tanstack/react-router'

import { type ProblemFilter, problemsQuery, summaryQuery } from '../api/queries'
import { ProblemList } from '../domain/ProblemList'
import { FieldHeader, PageBody, Section, Skeleton } from '../ui'
import styles from './Problems.module.css'

const route = getRouteApi('/app/problems')

const TABS: { id: ProblemFilter; label: string; empty: string }[] = [
  { id: 'active', label: 'Open', empty: 'No open problems in the departments you can see.' },
  { id: 'mine', label: 'Waiting on you', empty: 'Nothing is waiting on you.' },
  { id: 'resolved', label: 'Resolved', empty: 'No problems have been resolved yet.' },
]

export function Problems() {
  const { show } = route.useSearch()
  const filter = show ?? 'active'
  const list = useQuery(problemsQuery(filter))
  const summary = useQuery(summaryQuery)
  const now = summary.data?.data_at ? new Date(summary.data.data_at) : undefined
  const tab = TABS.find((t) => t.id === filter) ?? TABS[0]
  return (
    <>
      <FieldHeader
        title="Problems"
        description="Each problem is a change outside a metric's normal range, traced to where it started and given to the lead of that department."
      />
      <PageBody>
        <nav aria-label="Filter problems" className={styles.tabs}>
          {TABS.map((t) => (
            <Link key={t.id} to="/problems" search={{ show: t.id === 'active' ? undefined : t.id }}
              className={styles.tab} aria-current={t.id === filter ? 'page' : undefined}>
              {t.label}
              {t.id === 'active' && summary.data && <span className="num"> {summary.data.open_count}</span>}
              {t.id === 'mine' && summary.data && <span className="num"> {summary.data.needs_you_count}</span>}
            </Link>
          ))}
        </nav>
        <Section id="list" title={tab.label}>
          {list.data
            ? <ProblemList rows={list.data} now={now} empty={tab.empty} />
            : <div className={styles.loading}><Skeleton height={22} width="70%" /><Skeleton height={22} width="60%" /><Skeleton height={22} width="65%" /></div>}
        </Section>
      </PageBody>
    </>
  )
}
