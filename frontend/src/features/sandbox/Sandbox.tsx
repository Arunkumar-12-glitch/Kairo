// The sandbox: a simulated company whose clock you control. Start a fault, move time forward, and check whether
// Kairo found it and named the right cause (ground truth is shown only here, never on the problem itself).
import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import { ApiError } from '../../api/client'
import { type Sandbox as SandboxT, sandboxQuery } from '../../api/queries'
import { can, useSession } from '../../api/session'
import { dateTime } from '../../lib/format'
import { KpiRow, Button, PageHeader, InlineAlert, PageBody, Panel, Skeleton , Table } from '../../ui'
import { SPEED_LABEL, speedText, useSandboxControls } from './useSandboxControls'
import { GLOSSARY } from '../../lib/glossary'
import styles from './Sandbox.module.css'

function Clock({ sb }: { sb: SandboxT }) {
  const { feed, jump } = useSandboxControls()
  const f = sb.feed
  const running = f.status === 'running'
  return (
    <div className={styles.clock}>
      <div className={styles.clockRow}>
        <Button variant="primary" isPending={feed.isPending && feed.variables?.status !== undefined}
          onPress={() => feed.mutate({ status: running ? 'paused' : 'running' })}>
          {running ? 'Pause time' : 'Start time'}
        </Button>
        <div role="radiogroup" aria-label="Speed" className={styles.speeds}>
          {f.speeds.map((s) => (
            <button key={s} type="button" role="radio" aria-checked={f.speed === s} className={styles.speed}
              onClick={() => feed.mutate({ speed: s })}>
              {SPEED_LABEL[String(s)] ?? `${s}×`}
              <span className={styles.speedDetail}>{speedText(s, f.step_seconds)}</span>
            </button>
          ))}
        </div>
      </div>
      <div className={styles.clockRow}>
        <span className={styles.label}>Jump ahead</span>
        {[6, 24, 72].map((h) => (
          <Button key={h} size="s" isPending={jump.isPending && jump.variables === h} isDisabled={jump.isPending}
            onPress={() => jump.mutate(h)}>
            {h < 24 ? `${h} hours` : h === 24 ? '1 day' : `${h / 24} days`}
          </Button>
        ))}
      </div>
      {jump.error instanceof ApiError && <InlineAlert tone="error">{jump.error.message}</InlineAlert>}
    </div>
  )
}

export function Sandbox() {
  const session = useSession()
  const q = useQuery(sandboxQuery)
  const { fault, reset } = useSandboxControls()
  const control = can(session, 'sandbox.control')
  const [confirmReset, setConfirmReset] = useState(false)
  const sb = q.data
  if (q.error instanceof ApiError && q.error.status === 404) {
    return <><PageHeader title="Sandbox" description="This company uses live data, so it has no simulated clock." /><PageBody>{null}</PageBody></>
  }
  return (
    <>
      <PageHeader
        title="Sandbox"
        description={sb ? `${sb.feed.scenario_name}. ${sb.description}` : undefined}
      />
      <PageBody>
        {sb && (
          <KpiRow label="Sandbox summary" items={[
            { label: 'Simulated time', help: GLOSSARY.simulatedTime, value: new Date(sb.feed.sim_now).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) },
            { label: 'Clock', value: sb.feed.status === 'running' ? 'Running' : 'Paused', note: sb.feed.status === 'running' ? speedText(sb.feed.speed, sb.feed.step_seconds) : undefined },
            { label: 'Faults found', value: `${sb.ground_truth.filter((g) => g.detected).length} of ${sb.ground_truth.length}` },
          ]} />
        )}
        {!sb ? <Skeleton height={300} /> : (
          <div className={styles.cols}>
            <div className={styles.col}>
              {control && <Panel id="clock" title="Clock"><Clock sb={sb} /></Panel>}
              <Panel id="faults" title="Faults" meta={control ? 'Start one, then move time forward' : undefined}>
                <ul role="list" className={styles.faults}>
                  {sb.faults.map((f) => (
                    <li key={f.key} className={`${styles.fault} ${f.running_id ? styles.running : ''}`}>
                      <div>
                        <p className={styles.faultName}>{f.label}</p>
                        <p className={styles.faultMeta}>
                          {f.metric}{f.department ? `, ${f.department}` : ''}
                          {f.running_id && f.ends_at ? ` · until ${dateTime(f.ends_at)}` : ''}
                        </p>
                      </div>
                      {control && (
                        <Button size="s" variant="secondary"
                          isPending={fault.isPending && fault.variables?.key === f.key}
                          onPress={() => fault.mutate({ key: f.key, stop: f.running_id ?? undefined })}>
                          {f.running_id ? 'Stop' : 'Start'}
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
                {fault.error instanceof ApiError && <InlineAlert tone="error">{fault.error.message}</InlineAlert>}
              </Panel>
            </div>
            <div className={styles.col}>
              <Panel id="truth" title="Did Kairo find it?">
                {sb.ground_truth.length === 0 ? (
                  <p className={styles.muted}>Start a fault and move time forward. Each fault you inject is listed here with whether Kairo detected it and named the right cause.</p>
                ) : (
                  <Table>
                    <thead><tr><th scope="col">Fault</th><th scope="col">Started</th><th scope="col">Detected</th><th scope="col">Cause</th></tr></thead>
                    <tbody>
                      {sb.ground_truth.map((g) => (
                        <tr key={g.id}>
                          <td>{g.label}</td>
                          <td>{dateTime(g.started_at)}</td>
                          <td>{g.detected
                            ? <>{g.problem_id ? <Link to="/problems/$id" params={{ id: g.problem_id }}>#{g.problem_number}</Link> : 'Yes'}{g.detected_after_steps !== null ? `, after ${g.detected_after_steps} steps` : ''}</>
                            : <span className={styles.muted}>Not yet</span>}</td>
                          <td>{g.root_correct === null ? '–' : g.root_correct
                            ? <span className={styles.ok}>Right{g.confidence ? `, ${g.confidence.toLowerCase()} confidence` : ''}</span>
                            : <span className={styles.bad}>Wrong</span>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                )}
              </Panel>
              {control && (
                <Panel id="reset" title="Start over">
                  <p className={styles.muted}>Clears problems and faults and rebuilds 28 days of history. Departments, people and pages stay.</p>
                  <div className={styles.resetRow}>
                    {confirmReset ? (
                      <>
                        <p className={styles.confirm}>All problems and their timelines will be deleted. This can't be undone.</p>
                        <Button variant="danger" isPending={reset.isPending}
                          onPress={() => reset.mutate(undefined, { onSettled: () => setConfirmReset(false) })}>
                          Delete problems and reset
                        </Button>
                        <Button variant="quiet" onPress={() => setConfirmReset(false)}>Cancel</Button>
                      </>
                    ) : <Button variant="danger" onPress={() => setConfirmReset(true)}>Reset the sandbox</Button>}
                  </div>
                </Panel>
              )}
            </div>
          </div>
        )}
      </PageBody>
    </>
  )
}
