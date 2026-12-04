import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, getRouteApi } from '@tanstack/react-router'
import { useState } from 'react'

import { ApiError, api, call } from '../../api/client'
import { type Problem as ProblemT, problemQuery, seriesQuery, summaryQuery } from '../../api/queries'
import { useSession } from '../../api/session'
import { StatusPill } from './ProblemList'
import { SeriesChart } from '../data/SeriesChart'
import { Trace } from './Trace'
import { ago, dateTime, formatChange, formatMoney } from '../../lib/format'
import { Button, PageHeader, InlineAlert, PageBody, Panel, Skeleton, TextField , Table, StatusBadge } from '../../ui'
import { GLOSSARY } from '../../lib/glossary'
import { ProblemProgress } from './ProblemProgress'
import styles from './Problem.module.css'

const route = getRouteApi('/app/problems/$id')

const EVENT_LABEL: Record<string, string> = {
  opened: 'Opened',
  grew: 'More metrics joined',
  explained: 'Cause traced',
  acknowledged: 'Acknowledged',
  action_approved: 'Action approved',
  escalated: 'Escalated',
  resolved: 'Resolved',
  reopened: 'Reopened',
  feedback: 'Feedback given',
}

const NEXT_LABEL = { acknowledge: 'Acknowledge', approve: 'Approve action', resolve: 'Mark resolved' } as const

function Act({ p }: { p: ProblemT }) {
  const queryClient = useQueryClient()
  const { currency } = useSession().tenant
  const [note, setNote] = useState('')
  const act = useMutation({
    mutationFn: async (kind: 'acknowledge' | 'approve' | 'resolve') => {
      const path = { problem_id: p.id }
      if (kind === 'acknowledge') return call(api.POST('/api/v1/problems/{problem_id}/acknowledge', { params: { path } }))
      if (kind === 'approve') return call(api.POST('/api/v1/problems/{problem_id}/approve', { params: { path }, body: { note } }))
      return call(api.POST('/api/v1/problems/{problem_id}/resolve', { params: { path } }))
    },
    onSuccess: (data) => {
      queryClient.setQueryData(problemQuery(p.id).queryKey, data)
      void queryClient.invalidateQueries({ queryKey: ['problems', 'list'] })
      void queryClient.invalidateQueries({ queryKey: ['overview'] })
      setNote('')
    },
  })
  const next = p.next_action
  return (
    <div className={styles.act}>
      {p.action && <p className={styles.actionText}>{p.action.text}</p>}
      <dl className={styles.facts}>
        <div><dt>Owner</dt><dd>{p.owner?.name ? `${p.owner.name}, ${p.owner.unit_name}` : 'Not assigned'}</dd></div>
        {p.due_at && p.status !== 'resolved' && <div><dt>Due</dt><dd>{dateTime(p.due_at)}</dd></div>}
        {p.cost > 0 && <div><dt>Estimated cost so far</dt><dd className="num">{formatMoney(p.cost, currency)}</dd></div>}
        {p.escalation_level > 0 && <div><dt>Escalated</dt><dd>{p.escalation_level === 1 ? 'Once' : `${p.escalation_level} times`}</dd></div>}
      </dl>
      {p.outside_scope && (
        <InlineAlert title="The cause is outside your view">
          It started in {p.outside_scope.unit_name}.{' '}
          {p.outside_scope.lead_name ? `${p.outside_scope.lead_name} leads that department and has been told.` : ''}
        </InlineAlert>
      )}
      {act.error instanceof ApiError && <InlineAlert tone="error">{act.error.message}</InlineAlert>}
      {next && p.can_act && (
        <div className={styles.buttons}>
          {next === 'approve' && (
            <TextField label="Note for the timeline (optional)" value={note} onChange={setNote} maxLength={500} />
          )}
          <Button variant="primary" isPending={act.isPending} onPress={() => act.mutate(next)}>{NEXT_LABEL[next]}</Button>
          {next !== 'resolve' && (
            <Button variant="quiet" isDisabled={act.isPending} onPress={() => act.mutate('resolve')}>Resolve without action</Button>
          )}
        </div>
      )}
      {!p.can_act && p.status !== 'resolved' && (
        <p className={styles.muted}>Only the owner's department can act on this problem. You can follow it here.</p>
      )}
    </div>
  )
}

function Feedback({ p }: { p: ProblemT }) {
  const [sent, setSent] = useState<string | null>(null)
  const send = useMutation({
    mutationFn: (verdict: 'correct' | 'partial' | 'wrong') => call(api.POST('/api/v1/problems/{problem_id}/feedback',
      { params: { path: { problem_id: p.id } }, body: { verdict, note: '' } })),
    onSuccess: (_d, verdict) => setSent(verdict),
  })
  if (sent) return <p className={styles.muted} role="status">Thanks. Kairo uses this to weigh future explanations.</p>
  return (
    <div className={styles.feedback}>
      <p id="fb">Was the cause right?</p>
      <div role="group" aria-labelledby="fb" className={styles.buttons}>
        <Button size="s" onPress={() => send.mutate('correct')}>Yes</Button>
        <Button size="s" onPress={() => send.mutate('partial')}>Partly</Button>
        <Button size="s" onPress={() => send.mutate('wrong')}>No</Button>
      </div>
    </div>
  )
}

function TargetChart({ p }: { p: ProblemT }) {
  const target = p.metrics.find((m) => m.id === p.target_metric_id) ?? p.metrics.find((m) => m.role === 'noticed')
  const series = useQuery({ ...seriesQuery(target?.id ?? '', 168), enabled: !!target })
  if (!target) return null
  if (!series.data) return <Skeleton height={240} />
  const onset = new Date(target.onset).getTime()
  const from = series.data.points.findIndex((pt) => new Date(pt.ts).getTime() >= onset)
  return (
    <SeriesChart points={series.data.points} unit={target.unit} highlightFrom={from}
      tone={target.role === 'cause' ? 'cause' : 'affected'} label={`${target.name} over the last week`} />
  )
}

export function Problem() {
  const { id } = route.useParams()
  const q = useQuery(problemQuery(id))
  const summary = useQuery(summaryQuery)
  const now = summary.data?.data_at ? new Date(summary.data.data_at) : undefined
  if (q.error instanceof ApiError && q.error.status === 404) {
    return (
      <>
        <PageHeader title="This problem isn't available" description="It doesn't exist, or it belongs to departments outside your view." />
        <PageBody><Link to="/problems">Back to problems</Link></PageBody>
      </>
    )
  }
  const p = q.data
  if (!p) return <><PageHeader title={<Skeleton height={32} width="50%" />} /><PageBody><Skeleton height={240} /></PageBody></>
  return (
    <>
      <PageHeader
        breadcrumb={<><Link to="/problems">Problems</Link> / #{p.number}</>}
        title={p.title}
        description={<>Opened {ago(p.opened_at, now)}{p.owner?.name ? `, owned by ${p.owner.name}` : ''}{p.sandbox ? ' (sandbox)' : ''}</>}
        actions={<StatusPill status={p.status} />}
      />
      <PageBody>
        <Panel id="progress" title="Progress"><ProblemProgress p={p} /></Panel>
        {p.trace.length > 0 && (
          <Panel id="trace" title="How it travelled" help={GLOSSARY.cause}>
            <Trace label={`How problem ${p.number} travelled`}
              steps={p.trace.map((st) => ({ ...st, change: st.change ?? undefined, when: st.when ?? undefined }))} />
          </Panel>
        )}
        <div className={styles.cols}>
          <div className={styles.mainCol}>
            <Panel id="what" title="What happened" help={GLOSSARY.confidence}
              meta={p.confidence && <span className={`${styles.conf} ${styles[p.confidence]}`}>{p.confidence} confidence</span>}>
              <p className={styles.narrative}>{p.narrative}</p>
              <p className={styles.muted}>{p.confidence_reason}</p>
              {p.contributions.length > 0 && (
                <ul role="list" className={styles.shares}>
                  {p.contributions.map((c) => (
                    <li key={c.name}>
                      <span>{c.name}</span>
                      <span className={styles.bar} aria-hidden="true"><span style={{ width: `${c.share_pct}%` }} /></span>
                      <span className="num">{c.share_pct}%</span>
                    </li>
                  ))}
                  {p.unexplained_pct > 0 && (
                    <li className={styles.unexplained}>
                      <span>Not explained</span>
                      <span className={styles.bar} aria-hidden="true"><span style={{ width: `${p.unexplained_pct}%` }} /></span>
                      <span className="num">{p.unexplained_pct}%</span>
                    </li>
                  )}
                </ul>
              )}
            </Panel>
            <Panel id="chart" title="The change" help={GLOSSARY.normalRange}>
              <div className={styles.chart}><TargetChart p={p} /></div>
            </Panel>
            <Panel id="metrics" title="Metrics involved"
              meta={p.hidden_metrics > 0 ? `${p.hidden_metrics} more outside your view` : undefined}>
              <Table>
                <thead><tr><th scope="col">Metric</th><th scope="col">Department</th><th scope="col">Role</th><th scope="col">Change</th><th scope="col">Started</th></tr></thead>
                <tbody>
                  {p.metrics.map((m) => (
                    <tr key={m.id}>
                      <td><Link to="/data/metrics/$id" params={{ id: m.id }}>{m.name}</Link></td>
                      <td>{m.unit_name}</td>
                      <td><StatusBadge tone={m.role === 'cause' ? 'cause' : 'affected'}>{m.role === 'cause' ? 'Cause' : m.role === 'noticed' ? 'Noticed' : 'Affected'}</StatusBadge></td>
                      <td className="num">{formatChange(m.delta_pct)}</td>
                      <td>{dateTime(m.onset)}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </Panel>
          </div>
          <div className={styles.sideCol}>
            <Panel id="act" title={p.status === 'resolved' ? 'Outcome' : 'What to do'}>
              <Act p={p} />
              {p.status === 'resolved' && <Feedback p={p} />}
            </Panel>
            <Panel id="timeline" title="Timeline">
              <ol className={styles.timeline}>
                {p.timeline.map((e, i) => (
                  <li key={i}>
                    <p className={styles.tlKind}>{EVENT_LABEL[e.kind] ?? e.kind}{e.actor ? ` by ${e.actor}` : ''}</p>
                    {e.detail && <p className={styles.tlDetail}>{e.detail}</p>}
                    <p className={styles.tlTime}>{dateTime(e.data_at ?? e.at)}</p>
                  </li>
                ))}
              </ol>
            </Panel>
          </div>
        </div>
      </PageBody>
    </>
  )
}
