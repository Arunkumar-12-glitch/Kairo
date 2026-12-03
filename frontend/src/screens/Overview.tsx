import { useQuery } from '@tanstack/react-query'

import { api, call } from '../api/client'
import { can, useSession } from '../api/session'
import { Icon, PageHeader, Skeleton } from '../ui'
import styles from './Overview.module.css'

function greeting(now = new Date()): string {
  const h = now.getHours()
  return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'
}

interface Step {
  key: string
  title: string
  detail: string
  done: boolean
}

function SetupChecklist({ company, departments }: { company: string; departments: number | undefined }) {
  const steps: Step[] = [
    { key: 'departments', title: 'Add departments', done: (departments ?? 0) > 1,
      detail: 'Mirror how your company is organised, so each problem reaches the team that owns it.' },
    { key: 'data', title: 'Add data', done: false,
      detail: "Import a CSV or connect a source. Kairo learns each metric's normal range from its history." },
    { key: 'connections', title: 'Confirm connections', done: false,
      detail: 'Kairo suggests which metrics drive others; the leads of both departments confirm each one.' },
    { key: 'people', title: 'Invite people', done: false,
      detail: 'Give each person a role in their department. They see only what that role allows.' },
    { key: 'branding', title: 'Set your branding', done: false, detail: 'Add your logo and colour.' },
  ]
  const done = steps.filter((st) => st.done).length
  return (
    <section className={styles.section} aria-labelledby="setup-title">
      <div className={styles.sectionHeader}>
        <h2 id="setup-title" className={styles.sectionTitle}>Set up {company}</h2>
        <p className={styles.sectionMeta}>
          <span className="num">{done}</span> of <span className="num">{steps.length}</span> done
        </p>
      </div>
      {departments === undefined ? (
        <div className={styles.loading} aria-busy="true">
          <Skeleton height={20} width="60%" /><Skeleton height={20} width="70%" /><Skeleton height={20} width="50%" />
        </div>
      ) : (
        <ol className={styles.steps}>
          {steps.map((st) => (
            <li key={st.key} className={`${styles.step} ${st.done ? styles.done : ''}`}>
              <span className={styles.marker} aria-hidden="true">
                {st.done && <Icon name="check" size={14} />}
              </span>
              <div>
                <p className={styles.stepTitle}>
                  {st.title}
                  {st.done && <span className="visually-hidden"> (done)</span>}
                </p>
                <p className={styles.stepDetail}>{st.detail}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}

export function Overview() {
  const session = useSession()
  const units = useQuery({ queryKey: ['org-units'], queryFn: () => call(api.GET('/api/v1/org-units')) })
  const firstName = session.user.name.trim().split(/\s+/)[0]
  const company = session.branding.display_name
  const isAdmin = can(session, 'members.manage')

  return (
    <>
      <PageHeader
        size="display"
        title={`${greeting()}, ${firstName}`}
        description={isAdmin
          ? `${company} is ready. Kairo starts watching your numbers once it has departments and data.`
          : `Nothing needs your attention in ${company}.`}
      />
      {isAdmin && <SetupChecklist company={company} departments={units.data?.length} />}
    </>
  )
}
