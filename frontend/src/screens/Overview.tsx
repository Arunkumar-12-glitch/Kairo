import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { api, call } from '../api/client'
import { Trace } from '../domain/Trace'
import { EXAMPLE_TRACE } from '../domain/exampleTrace'
import { can, useSession } from '../api/session'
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

export function Overview() {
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
