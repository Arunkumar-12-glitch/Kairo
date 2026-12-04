// Overview: is anything wrong right now, and where? (frontend-architecture.md §2)
import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import { api, call } from '../../api/client'
import { type Department, type Summary, departmentsQuery, problemsQuery, summaryQuery } from '../../api/queries'
import { can, useSession } from '../../api/session'
import { formatChange, formatMoney, plural } from '../../lib/format'
import { ProblemList } from '../problems/ProblemList'
import { Trace } from '../problems/Trace'
import {
  Icon, type Kpi, KpiRow, ScopeNote, PageBody, PageHeader, Panel, PanelGrid, Skeleton, StatusBadge, type StatusTone, Table,
} from '../../ui'
import { GLOSSARY } from '../../lib/glossary'
import styles from './Overview.module.css'

const DEPT_STATUS: Record<Department['status'], [string, StatusTone]> = {
  cause: ['Cause', 'cause'],
  affected: ['Affected', 'affected'],
  healthy: ['Normal', 'good'],
}

function Departments({ departments }: { departments: Department[] }) {
  return (
    <Table>
      <thead>
        <tr><th scope="col">Department</th><th scope="col" className={styles.right}>In range</th><th scope="col" className={styles.right}>Status</th></tr>
      </thead>
      <tbody>
        {departments.map((d) => {
          const normal = d.metrics.filter((m) => m.status === 'normal').length
          const [label, tone] = DEPT_STATUS[d.status]
          return (
            <tr key={d.unit_id}>
              <td>
                <span className={styles.deptName}>{d.name}</span>
                {d.lead && <span className={styles.deptLead}>{d.lead.name}</span>}
              </td>
              <td className={`num ${styles.right}`}>{normal} of {d.metrics.length}</td>
              <td className={styles.right}><StatusBadge tone={tone}>{label}</StatusBadge></td>
            </tr>
          )
        })}
      </tbody>
    </Table>
  )
}

function TopProblem({ top }: { top: NonNullable<Summary['top']> }) {
  const cause = top.cause?.visible ? `${top.cause.name} in ${top.cause.unit_name}` : top.cause?.unit_name
  return (
    <Panel id="top" title="Most urgent problem" help={GLOSSARY.cause} meta={<Link to="/problems/$id" params={{ id: top.id }}>Open problem #{top.number}</Link>}>
      <div className={styles.top}>
        <p className={styles.topTitle}>{top.title}</p>
        <p className={styles.topMeta}>
          {cause && <>Started with {cause}</>}
          {cause && top.owner?.name && ' · '}
          {top.owner?.name && <>Owner {top.owner.name}</>}
        </p>
        {top.trace.length > 1 && (
          <div className={styles.trace}>
            <Trace steps={top.trace.map((st) => ({ ...st, change: st.change ?? undefined, when: st.when ?? undefined }))}
              label={`How problem ${top.number} travelled`} />
          </div>
        )}
      </div>
    </Panel>
  )
}

function Live({ summary }: { summary: Summary }) {
  const session = useSession()
  const departments = useQuery(departmentsQuery)
  const active = useQuery(problemsQuery('active'))
  const [wall] = useState(() => new Date())
  const now = summary.data_at ? new Date(summary.data_at) : wall
  const kpis: Kpi[] = [
    { label: 'Open problems', value: String(summary.open_count), help: GLOSSARY.problem },
    { label: 'Waiting on you', value: String(summary.needs_you_count), help: GLOSSARY.waitingOnYou },
    { label: 'Metrics in normal range', value: `${summary.metrics_normal} / ${summary.metrics_watched}`, help: GLOSSARY.normalRange },
  ]
  if (summary.money) {
    kpis.push({
      label: `${summary.money.name}, last 24 h`,
      value: formatMoney(summary.money.value_24h, session.tenant.currency),
      change: summary.money.change_pct !== null ? formatChange(summary.money.change_pct) : undefined,
    })
  }
  return (
    <>
      <PageHeader
        title="Overview"
        scope={<ScopeNote scope={session.scope} explain={GLOSSARY.scope} />}
        description={`Data up to ${now.toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}`}
      />
      <PageBody>
        <KpiRow items={kpis} label="Key figures" />
        {summary.top && summary.open_count > 0 && <TopProblem top={summary.top} />}
        <PanelGrid layout="wide">
          <Panel id="problems" title="Open problems" body="flush"
            meta={<Link to="/problems">{summary.open_count > 0 ? `View all ${plural(summary.open_count, 'problem')}` : 'View history'}</Link>}>
            {active.data
              ? <ProblemList rows={active.data.slice(0, 6)} now={now} empty="No open problems. A problem appears here when a metric leaves its normal range." />
              : <div className={styles.loading}><Skeleton height={20} width="70%" /><Skeleton height={20} width="55%" /></div>}
          </Panel>
          <Panel id="departments" title="Departments" body="flush" meta={<Link to="/map">Cause map</Link>}>
            {departments.data
              ? <Departments departments={departments.data} />
              : <div className={styles.loading}><Skeleton height={20} /><Skeleton height={20} /><Skeleton height={20} /></div>}
          </Panel>
        </PanelGrid>
      </PageBody>
    </>
  )
}

interface Step {
  key: string
  title: string
  detail: string
  done: boolean
  to?: string
}

function Setup() {
  const session = useSession()
  const units = useQuery({ queryKey: ['org-units'], queryFn: () => call(api.GET('/api/v1/org-units')) })
  const isAdmin = can(session, 'members.manage')
  const steps: Step[] = [
    { key: 'departments', title: 'Add departments', to: '/people/departments', done: (units.data?.length ?? 0) > 1,
      detail: 'Mirror how the company is organised, so each problem reaches the team that owns it.' },
    { key: 'data', title: 'Add data', to: '/data', done: false,
      detail: "Import a CSV or connect a source. Kairo learns each metric's normal range from its history." },
    { key: 'people', title: 'Invite people', to: '/people', done: false,
      detail: 'Give each person a role in their department. They see only what that role allows.' },
  ]
  return (
    <>
      <PageHeader title="Overview" description="Once Kairo has departments and data, this page shows what changed, why, and who should act." />
      <PageBody>
        {isAdmin ? (
          <Panel id="setup" title="Set up your company" body="flush"
            meta={<><span className="num">{steps.filter((s) => s.done).length}</span> of <span className="num">{steps.length}</span> done</>}>
            <ol className={styles.steps}>
              {steps.map((st) => (
                <li key={st.key} className={styles.step}>
                  <span className={`${styles.check} ${st.done ? styles.done : ''}`} aria-hidden="true">
                    {st.done && <Icon name="check" size={14} />}
                  </span>
                  <div className={styles.stepText}>
                    <p className={styles.stepTitle}>{st.title}{st.done && <span className="visually-hidden"> (done)</span>}</p>
                    <p className={styles.stepDetail}>{st.detail}</p>
                  </div>
                  {st.to && !st.done && <Link to={st.to} className={styles.stepLink}>Start</Link>}
                </li>
              ))}
            </ol>
          </Panel>
        ) : (
          <Panel id="empty" title="Nothing to show yet">
            <p className={styles.muted}>Your administrator hasn't added data yet. This page fills in once they do.</p>
          </Panel>
        )}
      </PageBody>
    </>
  )
}

export function Overview() {
  const summary = useQuery(summaryQuery)
  if (!summary.data) {
    return (
      <>
        <PageHeader title="Overview" />
        <PageBody><Skeleton height={88} /><Skeleton height={240} /></PageBody>
      </>
    )
  }
  return summary.data.metrics_watched === 0 ? <Setup /> : <Live summary={summary.data} />
}
