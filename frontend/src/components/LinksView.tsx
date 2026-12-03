import { useCallback, useEffect, useState } from 'react'
import { api, ApiError, type Link, type LinkEnd, type OrgNode } from '../api'
import { firstName, hueFor } from '../people'
import { useTime, useWorkspace } from '../workspace'

type Props = { org: OrgNode[]; readOnly: boolean }

function strength(p: number | null): string {
  if (p === null) return 'Not enough data to test'
  if (p < 1e-10) return 'Very strong evidence in the data'
  if (p < 1e-4) return 'Strong evidence in the data'
  return 'Some evidence in the data'
}

/**
 * The cause-and-effect map, reviewed by the people who own it. Kairo traces causes only along links
 * that every department involved has confirmed; it suggests new ones from the data and flags old ones
 * the data no longer supports.
 */
export function LinksView({ org, readOnly }: Props) {
  const [links, setLinks] = useState<Link[] | null>(null)
  const [canRecheck, setCanRecheck] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [showRejected, setShowRejected] = useState(false)
  const { refresh } = useWorkspace()

  const load = useCallback(() => {
    api
      .links()
      .then((r) => {
        setLinks(r.links)
        setCanRecheck(r.can_recheck)
      })
      .catch((e) => setMsg(String(e)))
  }, [])
  useEffect(load, [load])

  async function act(id: string, fn: () => Promise<Link>, done: (l: Link) => string) {
    setBusy(id)
    setMsg(null)
    try {
      const l = await fn()
      setLinks((ls) => ls?.map((x) => (x.id === l.id ? l : x)) ?? null)
      setMsg(done(l))
      refresh()
    } catch (e) {
      setMsg(e instanceof ApiError ? e.message.charAt(0).toUpperCase() + e.message.slice(1) + '.' : String(e))
    } finally {
      setBusy(null)
    }
  }

  async function confirmAll(ids: string[]) {
    setBusy('all')
    setMsg(null)
    let done = 0
    try {
      for (const id of ids) {
        const l = await api.confirmLink(id)
        setLinks((ls) => ls?.map((x) => (x.id === l.id ? l : x)) ?? null)
        done += 1
      }
      setMsg(`Confirmed ${done} ${done === 1 ? 'link' : 'links'}.`)
    } catch (e) {
      setMsg(`Confirmed ${done}, then stopped: ${e instanceof ApiError ? e.message : String(e)}`)
    } finally {
      setBusy(null)
      refresh()
    }
  }

  async function recheck() {
    setBusy('recheck')
    setMsg(null)
    try {
      const r = await api.checkLinks()
      setLinks(r.links)
      setMsg(r.suggested ? `Found ${r.suggested} new ${r.suggested === 1 ? 'link' : 'links'} to review.` : 'Nothing new in the data.')
      refresh()
    } catch (e) {
      setMsg(String(e))
    } finally {
      setBusy(null)
    }
  }

  if (!links) return <div className="page"><p className="section__empty" aria-busy="true">Loading the map…</p></div>

  const mine = links.filter((l) => l.status === 'proposed' && l.can_confirm)
  const waiting = links.filter((l) => l.status === 'proposed' && !l.can_confirm)
  const confirmed = links.filter((l) => l.status === 'approved')
  const rejected = links.filter((l) => l.status === 'rejected')
  const unsupported = confirmed.filter((l) => l.validation === 'unsupported')

  return (
    <div className="page">
      <div className="page__inner">
        <header className="page__head">
          <div>
            <h1 className="page__title">How your numbers connect</h1>
            <p className="page__lede">
              Kairo only traces a cause along links that every department involved has confirmed. It suggests new links when one
              number reliably moves a little after another, and each department vouches for its own side without seeing the
              other side&rsquo;s numbers.
            </p>
          </div>
          {canRecheck && !readOnly && (
            <button className="btn" onClick={recheck} disabled={busy !== null}>
              {busy === 'recheck' ? 'Checking…' : 'Check the data again'}
            </button>
          )}
        </header>
        {msg && <p className="notice" role="status">{msg}</p>}

        <section className="section" aria-labelledby="mine-h">
          <div className="section__bar">
            <h2 id="mine-h" className="section__title">
              Needs your confirmation{mine.length > 0 && <span className="section__count">{mine.length}</span>}
            </h2>
            {mine.length > 1 && !readOnly && (
              <button className="btn" disabled={busy !== null} onClick={() => confirmAll(mine.map((l) => l.id))}>
                {busy === 'all' ? 'Confirming…' : `Confirm all ${mine.length}`}
              </button>
            )}
          </div>
          {mine.length ? (
            <div className="links">
              {mine.map((l) => (
                <LinkCard key={l.id} link={l} org={org} busy={busy === l.id} readOnly={readOnly}
                  onConfirm={() => act(l.id, () => api.confirmLink(l.id), (x) => x.status === 'approved'
                    ? 'Link confirmed. Kairo now traces causes along it.'
                    : `Your side is confirmed. Waiting on ${x.sides.filter((s) => !s.confirmed_by).map((s) => s.org_name).join(' and ')}.`)}
                  onReject={() => act(l.id, () => api.rejectLink(l.id), () => 'Link rejected. Kairo will not suggest it again.')}
                />
              ))}
            </div>
          ) : (
            <p className="section__empty">Nothing is waiting on you.</p>
          )}
        </section>

        {waiting.length > 0 && (
          <section className="section" aria-labelledby="wait-h">
            <h2 id="wait-h" className="section__title">Waiting on another department<span className="section__count">{waiting.length}</span></h2>
            <div className="links">
              {waiting.map((l) => <LinkCard key={l.id} link={l} org={org} busy={false} readOnly />)}
            </div>
          </section>
        )}

        {unsupported.length > 0 && (
          <section className="section" aria-labelledby="unsup-h">
            <h2 id="unsup-h" className="section__title">The data no longer supports these</h2>
            <p className="section__note">They were declared or confirmed earlier, but recent numbers show no link. Check whether they still hold.</p>
            <div className="links">
              {unsupported.map((l) => (
                <LinkCard key={l.id} link={l} org={org} busy={busy === l.id} readOnly={readOnly || !l.can_reject}
                  onReject={() => act(l.id, () => api.rejectLink(l.id), () => 'Link retired. Kairo no longer traces causes along it.')} />
              ))}
            </div>
          </section>
        )}

        <section className="section" aria-labelledby="ok-h">
          <h2 id="ok-h" className="section__title">Confirmed<span className="section__count">{confirmed.length}</span></h2>
          {confirmed.length ? (
            <ul className="linklist">
              {confirmed.map((l) => (
                <li key={l.id}>
                  <End end={l.from} org={org} />
                  <span className="linklist__arrow" aria-label="drives">→</span>
                  <End end={l.to} org={org} />
                  <span className="linklist__meta">
                    {l.provenance === 'declared' ? 'Declared' : `Suggested, confirmed${l.decided_by ? ` by ${firstName(l.decided_by)}` : ''}`}
                    {l.validation === 'supported' ? ', supported by the data' : ''}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="section__empty">No links are confirmed yet, so Kairo can spot changes but cannot trace their causes.</p>
          )}
        </section>

        {rejected.length > 0 && (
          <section className="section">
            <button className="link" onClick={() => setShowRejected((s) => !s)} aria-expanded={showRejected}>
              {showRejected ? 'Hide' : 'Show'} {rejected.length} rejected {rejected.length === 1 ? 'link' : 'links'}
            </button>
            {showRejected && (
              <ul className="linklist linklist--muted">
                {rejected.map((l) => (
                  <li key={l.id}>
                    <End end={l.from} org={org} />
                    <span className="linklist__arrow" aria-hidden>→</span>
                    <End end={l.to} org={org} />
                    <span className="linklist__meta">Rejected{l.decided_by ? ` by ${firstName(l.decided_by)}` : ''}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
      </div>
    </div>
  )
}

function End({ end, org }: { end: LinkEnd; org: OrgNode[] }) {
  return (
    <span className={`end${end.visible ? '' : ' end--hidden'}`}>
      <span className="end__swatch" style={{ background: hueFor(end.org_node, org) }} aria-hidden />
      <span className="end__name">{end.visible ? end.name : `A metric in ${end.org_name}`}</span>
      {end.visible && <span className="end__org">{end.org_name}</span>}
    </span>
  )
}

function LinkCard({ link, org, busy, readOnly, onConfirm, onReject }: {
  link: Link; org: OrgNode[]; busy: boolean; readOnly: boolean; onConfirm?: () => void; onReject?: () => void
}) {
  const time = useTime()
  const [lo, hi] = link.lag
  const lag = lo === hi ? time.duration(lo) : `${lo} to ${time.duration(hi)}`
  const fromName = link.from.visible ? link.from.name : `a metric in ${link.from.org_name}`
  const toName = link.to.visible ? link.to.name : `a metric in ${link.to.org_name}`
  const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
  const mySides = link.sides.filter((s) => s.yours && !s.confirmed_by).map((s) => s.org_name)
  return (
    <article className="linkcard">
      <div className="linkcard__pair">
        <End end={link.from} org={org} />
        <span className="linkcard__arrow" aria-label="drives">→</span>
        <End end={link.to} org={org} />
      </div>
      <p className="linkcard__why">
        {cap(`a change in ${fromName} shows up in ${toName} about ${lag} later.`)}{' '}
        {link.status === 'approved' ? '' : strength(link.p_value) + '.'}
      </p>
      <ul className="linkcard__sides">
        {link.sides.map((s) => (
          <li key={s.org_node} className={s.confirmed_by ? 'is-done' : undefined}>
            <span className="end__swatch" style={{ background: hueFor(s.org_node, org) }} aria-hidden />
            {s.org_name}: {s.confirmed_by ? `confirmed by ${firstName(s.confirmed_by)}` : s.yours ? 'waiting on you' : 'waiting'}
          </li>
        ))}
      </ul>
      {!readOnly && (onConfirm || onReject) && (
        <div className="linkcard__actions">
          {onConfirm && link.can_confirm && (
            <button className="btn btn--primary" disabled={busy} onClick={onConfirm}>
              {mySides.length > 1 ? 'Confirm for both' : `Confirm for ${mySides[0] ?? 'my department'}`}
            </button>
          )}
          {onReject && link.can_reject && (
            <button className="btn" disabled={busy} onClick={onReject}>
              {link.status === 'approved' ? 'Retire link' : 'Reject'}
            </button>
          )}
        </div>
      )}
    </article>
  )
}
