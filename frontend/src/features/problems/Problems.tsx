import { useQuery } from '@tanstack/react-query'
import { getRouteApi } from '@tanstack/react-router'

import { type ProblemFilter, problemsQuery, summaryQuery } from '../../api/queries'
import { ProblemList } from './ProblemList'
import { PageBody, PageHeader, Panel, ScopeNote, Skeleton, Tabs } from '../../ui'
import { GLOSSARY } from '../../lib/glossary'
import { useSession } from '../../api/session'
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
  const session = useSession()
  return (
    <>
      <PageHeader
        title="Problems"
        description="Changes outside a metric's normal range, traced to where they started and given to the department that owns the cause."
        scope={<ScopeNote scope={session.scope} explain={GLOSSARY.scope} />}
        tabs={<Tabs label="Filter problems" items={TABS.map((t) => ({
          to: '/problems',
          label: t.label,
          search: { show: t.id === 'active' ? undefined : t.id },
          current: t.id === filter,
          meta: t.id === 'active' ? summary.data?.open_count : t.id === 'mine' ? summary.data?.needs_you_count : undefined,
        }))} />}
      />
      <PageBody>
        <Panel id="list" title={`${tab.label} problems`} body="flush">
          {list.data
            ? <ProblemList rows={list.data} now={now} empty={tab.empty} />
            : <div className={styles.loading}><Skeleton height={22} width="70%" /><Skeleton height={22} width="60%" /><Skeleton height={22} width="65%" /></div>}
        </Panel>
      </PageBody>
    </>
  )
}
