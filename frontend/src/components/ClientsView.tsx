import { api, type Client, type ClientStatus, type OrgNode } from '../api'
import { usePoll } from '../usePoll'
import { fmtMoney, fmtPct } from '../format'
import { hueFor } from '../people'
import { Avatar } from './Avatar'
import { Sparkline } from './Sparkline'

function Stat({ label, value, tone }: { label: string; value: string | number; tone?: 'ripple' }) {
  return (
    <div className={`tile${tone ? ` tile--${tone}` : ''}`}>
      <span className="tile__name">{label}</span>
      <span className="tile__value">{value}</span>
    </div>
  )
}

const STATUS: Record<ClientStatus, string> = { healthy: 'Healthy', at_risk: 'At risk', renewal: 'Renewal due' }
const ORDER: Record<ClientStatus, number> = { at_risk: 0, renewal: 1, healthy: 2 }

export function ClientsView({ org, refreshKey }: { org: OrgNode[]; refreshKey: unknown }) {
  const { data, error } = usePoll(api.clients, refreshKey, 5000)
  const rows = [...(data?.clients ?? [])].sort((a, b) => ORDER[a.status] - ORDER[b.status] || b.share_pct - a.share_pct)
  const sales = org.find((o) => o.name === 'Sales')
  const hue = sales ? hueFor(sales.id, org) : '#4a5562'
  const revenue = rows.reduce((s, c) => s + (c.revenue_24h ?? 0), 0)
  const atRisk = rows.filter((c) => c.status === 'at_risk')
  const renewals = rows.filter((c) => c.renewal_in_days !== null && c.renewal_in_days <= 7)

  return (
    <div className="page">
      <div className="page__inner">
        <header className="page__head">
          <h1 className="page__title">Clients</h1>
          <p className="page__lede">Your customer accounts, what they brought in over the last day, and which ones an open problem is reaching.</p>
        </header>

        {error && <p className="form__error" role="alert">{error}</p>}

        {data && rows.length === 0 ? (
          <p className="section__empty">Client accounts belong to Sales, which is outside your view.</p>
        ) : (
          <>
            <div className="tiles tiles--compact">
              <Stat label="Revenue, last 24 hours" value={fmtMoney(revenue)} />
              <Stat label="Accounts at risk" value={atRisk.length} tone={atRisk.length ? 'ripple' : undefined} />
              <Stat label="Renewals in the next 7 days" value={renewals.length} />
              <Stat label="Accounts" value={rows.length} />
            </div>

            {atRisk.length > 0 && (
              <p className="callout">
                <strong>{atRisk.length === 1 ? '1 account is' : `${atRisk.length} accounts are`}</strong>{' '}
                {atRisk[0].risk ? atRisk[0].risk[0].toLowerCase() + atRisk[0].risk.slice(1) : 'at risk'}. Expect lower orders from them
                until it is resolved.
              </p>
            )}

            <div className="table-wrap">
              <table className="table table--clients">
                <thead>
                  <tr>
                    <th>Client</th>
                    <th>Account manager</th>
                    <th className="num">Revenue, 24 h</th>
                    <th>Last 2 days</th>
                    <th className="num">Share</th>
                    <th>Renewal</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((c) => (
                    <ClientRow key={c.id} c={c} hue={hue} />
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

function ClientRow({ c, hue }: { c: Client; hue: string }) {
  const trend = (c.trend ?? []).filter((v): v is number => v !== null)
  const sorted = [...trend].sort((a, b) => a - b)
  const normal = sorted[sorted.length >> 1] ?? 0
  const baseline = trend.length ? { normal, spread: Math.max(normal * 0.01, 1) } : undefined
  return (
    <tr>
      <td>
        <span className="person-cell__name">{c.name}</span>
        <span className="person-cell__title">
          {c.segment}, {c.region}
          {c.since && `, since ${c.since}`}
        </span>
      </td>
      <td>
        {c.account_manager ? (
          <span className="who">
            <Avatar name={c.account_manager.name} hue={hue} size={22} />
            {c.account_manager.name}
          </span>
        ) : (
          '–'
        )}
      </td>
      <td className="num">
        {c.revenue_24h !== undefined ? fmtMoney(c.revenue_24h) : '–'}
        {c.change_pct !== undefined && c.change_pct !== null && (
          <span className={`delta${c.change_pct <= -5 ? ' delta--down' : ''}`}>{fmtPct(c.change_pct)}</span>
        )}
      </td>
      <td>
        <Sparkline values={trend} baseline={baseline} width={96} height={24} className={`table__spark${c.status === 'at_risk' ? ' is-risk' : ''}`} />
      </td>
      <td className="num">{c.share_pct}%</td>
      <td>{c.renewal_in_days === null ? <span className="muted">Not due</span> : c.renewal_in_days === 0 ? 'Today' : `In ${c.renewal_in_days} d`}</td>
      <td>
        <span className={`pill pill--${c.status}`} title={c.risk ?? undefined}>
          {STATUS[c.status]}
        </span>
      </td>
    </tr>
  )
}
