import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import { api, call } from '../api/client'
import { type Department, type Summary, departmentsQuery, problemsQuery, summaryQuery } from '../api/queries'
import { can, useSession } from '../api/session'
import { ProblemList } from '../domain/ProblemList'
import { Strip } from '../domain/Strip'
import { Trace } from '../domain/Trace'
import { EXAMPLE_TRACE } from '../domain/exampleTrace'
import { formatChange, formatMoney, formatValue, plural } from '../domain/format'
import { FieldHeader, Icon, PageBody, Section, Skeleton } from '../ui'
import styles from './Overview.module.css'

function greeting(now: Date): string {
  const h = now.getHours()
  return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'
}

interface Step {
  key: string
  title: string
  detail: string
  done: boolean
}

function SetupSteps({ departments }: { departments: number | undefined }) {
  const steps: Step[] = [
    { key: 'departments', title: 'Add departments', done: (departments ?? 0) > 1,
      detail: 'Mirror how the company is organised, so each problem reaches the team that owns it.' },
    { key: 'data', title: 'Add data', done: false,
      detail: "Import a CSV or connect a source. Kairo learns each metric's normal range from its history." },
    { key: 'connections', title: 'Confirm connections', done: false,
      detail: 'Kairo suggests which metrics drive others; the leads of both departments confirm each one.' },
    { key: 'people', title: 'Invite people', done: false,
      detail: 'Give each person a role in their department. They see only what that role allows.' },
    { key: 'branding', title: 'Set your branding', done: false,
      detail: 'Your logo and colour replace the defaults everywhere, including this band.' },
  ]
  const done = steps.filter((st) => st.done).length
  return (
    <Section id="setup" title="Getting started" meta={<><span className="num">{done}</span> of <span className="num">{steps.length}</span> done</>}>
      {departments === undefined ? (
        <div className={styles.loading} aria-busy="true">
          <Skeleton height={22} width="45%" /><Skeleton height={22} width="55%" /><Skeleton height={22} width="40%" />
        </div>
      ) : (
        <ol className={styles.steps}>
          {steps.map((st, i) => (
            <li key={st.key} className={`${styles.step} ${st.done ? styles.done : ''}`}>
              <span className={`num ${styles.n}`} aria-hidden="true">
                {st.done ? <Icon name="check" size={22} /> : String(i + 1).padStart(2, '0')}
              </span>
              <div>
                <p className={styles.title}>
                  {st.title}
                  {st.done && <span className="visually-hidden"> (done)</span>}
                </p>
                <p className={styles.detail}>{st.detail}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
    </Section>
  )
}

function Departments({ departments }: { departments: Department[] }) {
  return (
    <ul role="list" className={styles.depts}>
      {departments.map((d) => (
        <li key={d.unit_id} className={`${styles.dept} ${styles[d.status]}`}>
          <div className={styles.deptHead}>
            <h3 className={styles.deptName}>{d.name}</h3>
            <span className={styles.deptStatus}>
              {d.status === 'cause' ? 'A problem started here' : d.status === 'affected' ? 'Affected' : 'Normal'}
            </span>
          </div>
          {d.lead && <p className={styles.deptLead}>Lead: {d.lead.name}</p>}
          <ul role="list" className={styles.metrics}>
            {d.metrics.map((m) => (
              <li key={m.metric_id} className={styles.metric}>
                <div className={styles.metricText}>
                  <Link to="/data/metrics/$id" params={{ id: m.metric_id }} className={styles.metricName}>{m.name}</Link>
                  <span className={`num ${styles.metricValue}`}>{formatValue(m.value, m.unit)}</span>
                  {m.change_pct !== null && (
                    <span className={`num ${styles.metricChange}`}>{formatChange(m.change_pct)} vs normal</span>
                  )}
                </div>
                <Strip points={m.points} low={m.low} high={m.high} onsetIndex={m.onset_index} status={m.status}
                  label={`${m.name}, last 48 readings${m.status === 'normal' ? ', within normal range' : ', outside normal range'}`} />
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  )
}

function headline(summary: Summary, company: string): string {
  if (summary.top && summary.open_count > 0) return summary.top.title
  if (summary.metrics_watched === 0) return `${company} is set up. Next, tell Kairo what to watch.`
  return `Nothing is out of the ordinary in ${company}.`
}

function Live({ summary }: { summary: Summary }) {
  const session = useSession()
  const departments = useQuery(departmentsQuery)
  const active = useQuery(problemsQuery('active'))
  const top = summary.top
  const [wall] = useState(() => new Date())
  const now = summary.data_at ? new Date(summary.data_at) : wall
  const stats = [
    { label: 'Open problems', value: String(summary.open_count) },
    { label: 'Waiting on you', value: String(summary.needs_you_count) },
    { label: 'Metrics in normal range', value: `${summary.metrics_normal} of ${summary.metrics_watched}` },
  ]
  if (summary.money) {
    stats.push({ label: `${summary.money.name}, last 24 h`, value: formatMoney(summary.money.value_24h, session.tenant.currency),
      change: summary.money.change_pct !== null ? formatChange(summary.money.change_pct) : undefined } as typeof stats[0])
  }
  const firstName = session.user.name.trim().split(/\s+/)[0]
  return (
    <>
      <FieldHeader
        size="headline"
        context={`${greeting(wall)}, ${firstName} · data to ${now.toLocaleString(undefined, { weekday: 'long', hour: '2-digit', minute: '2-digit' })}`}
        title={headline(summary, session.branding.display_name)}
        description={top
          ? <>{top.cause?.visible ? `It started with ${top.cause.name} in ${top.cause.unit_name}.` : top.cause ? `It started in ${top.cause.unit_name}.` : ''}{' '}
              {top.owner?.name ? `${top.owner.name} owns it.` : ''}{' '}
              <Link to="/problems/$id" params={{ id: top.id }}>Open problem #{top.number}</Link></>
          : 'Kairo checks every metric against its normal range as readings arrive, and traces any change back to where it started.'}
        stats={stats}
      >
        {top && top.trace.length > 1 && (
          <Trace steps={top.trace.map((st) => ({ ...st, change: st.change ?? undefined, when: st.when ?? undefined }))}
            tone="field" label={`How problem ${top.number} travelled`} />
        )}
      </FieldHeader>
      <PageBody>
        <div className={styles.cols}>
          <Section id="problems" title="Open problems"
            meta={<Link to="/problems">{summary.open_count > 0 ? `All ${plural(summary.open_count, 'problem')}` : 'History'}</Link>}>
            {active.data
              ? <ProblemList rows={active.data.slice(0, 6)} now={now} empty="No open problems. Kairo will add one here the moment a metric leaves its normal range and the cause is traced." />
              : <div className={styles.loading}><Skeleton height={22} width="70%" /><Skeleton height={22} width="55%" /></div>}
          </Section>
          <Section id="departments" title="Departments" meta={<Link to="/map">Cause map</Link>}>
            {departments.data
              ? <Departments departments={departments.data} />
              : <div className={styles.loading}><Skeleton height={44} /><Skeleton height={44} /><Skeleton height={44} /></div>}
          </Section>
        </div>
      </PageBody>
    </>
  )
}

function Setup() {
  const session = useSession()
  const units = useQuery({ queryKey: ['org-units'], queryFn: () => call(api.GET('/api/v1/org-units')) })
  const [now] = useState(() => new Date()) // fixed for the visit; the greeting need not tick
  const firstName = session.user.name.trim().split(/\s+/)[0]
  const company = session.branding.display_name
  const isAdmin = can(session, 'members.manage')
  const date = now.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })

  return (
    <>
      <FieldHeader
        size="headline"
        context={`${greeting(now)}, ${firstName} · ${date}`}
        title={isAdmin ? `${company} is set up. Next, tell Kairo what to watch.` : `Nothing needs you in ${company}.`}
        description={isAdmin
          ? 'Once Kairo has departments and data, this page shows what changed, why, and who should act.'
          : undefined}
      />
      <PageBody>
        {isAdmin && (
          <div className={styles.cols}>
            <SetupSteps departments={units.data?.length} />
            <Section id="preview" title="What this page will show">
              <p className={styles.previewLead}>
                When a number moves outside its normal range, Kairo traces it back to where it started and shows
                the route here, with the team that owns the cause.
              </p>
              <figure className={styles.preview}>
                <figcaption className={styles.caption}>Example: why repeat orders fell</figcaption>
                <Trace steps={EXAMPLE_TRACE} label="Example trace from carrier delay to repeat orders" />
              </figure>
            </Section>
          </div>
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
        <FieldHeader size="headline" title={<Skeleton height={48} width="60%" />} />
        <PageBody><div className={styles.loading}><Skeleton height={22} width="45%" /><Skeleton height={22} width="55%" /></div></PageBody>
      </>
    )
  }
  return summary.data.metrics_watched === 0 ? <Setup /> : <Live summary={summary.data} />
}
