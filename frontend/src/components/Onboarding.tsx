import { useMemo, useState } from 'react'
import { api, ApiError, SAMPLE_CSV, type Me, type TablePreview } from '../api'

type Props = { onCancel: () => void; onSignedIn: (token: string, me: Me) => void }

// First guesses only; every department is editable. They save typing on common exports.
const GUESSES: [RegExp, string][] = [
  [/ad\b|ads|campaign|marketing|visit|traffic|signup|lead|impression|click/i, 'Marketing'],
  [/error|latency|uptime|response|deploy|checkout|server|api|crash|incident/i, 'Engineering'],
  [/order|deal|pipeline|quota|booking|cart/i, 'Sales'],
  [/revenue|cost|profit|margin|income|spend|cash|mrr|arr|\$/i, 'Finance'],
  [/support|ticket|chat|complaint|nps|csat|churn|refund/i, 'Support'],
  [/stock|inventory|shipment|delivery|warehouse|supplier|lead time/i, 'Operations'],
]
const MONEY = /revenue|sales|income|gmv|mrr|arr/i

function guess(column: string): string {
  return GUESSES.find(([re]) => re.test(column))?.[1] ?? ''
}

function spacing(seconds: number): string {
  if (seconds % 86400 === 0) return seconds === 86400 ? 'one per day' : `one every ${seconds / 86400} days`
  if (seconds % 3600 === 0) return seconds === 3600 ? 'one per hour' : `one every ${seconds / 3600} hours`
  return `one every ${Math.round(seconds / 60)} minutes`
}

export function Onboarding({ onCancel, onSignedIn }: Props) {
  const [csv, setCsv] = useState<string | null>(null)
  const [fileName, setFileName] = useState('')
  const [preview, setPreview] = useState<TablePreview | null>(null)
  const [depts, setDepts] = useState<Record<string, string>>({})
  const [money, setMoney] = useState<string | null>(null)
  const [company, setCompany] = useState('')
  const [owner, setOwner] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function load(text: string, name: string) {
    setBusy(true)
    setError(null)
    try {
      const p = await api.preview(text)
      setCsv(text)
      setFileName(name)
      setPreview(p)
      const usable = p.columns.filter((c) => c.numeric)
      setDepts(Object.fromEntries(usable.map((c) => [c.name, guess(c.name)])))
      setMoney(usable.find((c) => MONEY.test(c.name))?.name ?? null)
      if (!company) setCompany(name.replace(/\.csv$/i, '').replace(/[_-]+/g, ' ').replace(/\b\w/g, (m) => m.toUpperCase()))
    } catch (e) {
      setError(e instanceof ApiError ? `This file can't be used: ${e.message}.` : String(e))
    } finally {
      setBusy(false)
    }
  }

  async function onFile(f: File | undefined) {
    if (!f) return
    if (f.size > 5 * 1024 * 1024) {
      setError('This file is larger than 5 MB. Export fewer rows or columns and try again.')
      return
    }
    await load(await f.text(), f.name)
  }

  async function useSample() {
    setBusy(true)
    try {
      const r = await fetch(SAMPLE_CSV)
      if (!r.ok) throw new Error(r.statusText)
      await load(await r.text(), 'online_store.csv')
    } catch (e) {
      setError(`Couldn't load the sample: ${String(e)}`)
      setBusy(false)
    }
  }

  const assigned = Object.values(depts).filter((d) => d.trim()).length
  const departments = useMemo(() => [...new Set(Object.values(depts).map((d) => d.trim()).filter(Boolean))].sort(), [depts])
  const canCreate = !!csv && assigned > 0 && company.trim() && owner.trim() && password.length >= 8

  async function create(e: React.FormEvent) {
    e.preventDefault()
    if (!csv || !canCreate) return
    setBusy(true)
    setError(null)
    try {
      const r = await api.createWorkspace({ csv, company, owner_name: owner, password, departments: depts, money_column: money })
      try {
        window.history.replaceState(null, '', `?workspace=${encodeURIComponent(r.workspace)}`)
      } catch {
        /* history unavailable: the owner can still sign in with the link shown later */
      }
      onSignedIn(r.token, r.me)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err))
      setBusy(false)
    }
  }

  return (
    <main className="onboard">
      <header className="onboard__head">
        <button className="link" onClick={onCancel}>Back to sign in</button>
        <h1 className="onboard__title">Try Kairo on your data</h1>
        <p className="onboard__lede">
          Upload a CSV with one row per hour or day and one column per metric. Kairo learns what normal looks like from the first
          70% of rows, suggests how your metrics connect, and replays the rest as if it were live.
        </p>
      </header>

      {!preview ? (
        <section className="onboard__step" aria-labelledby="step1">
          <h2 id="step1" className="section__title">Choose a file</h2>
          <label className="drop">
            <input type="file" accept=".csv,text/csv" onChange={(e) => onFile(e.target.files?.[0])} disabled={busy} />
            <span className="drop__main">{busy ? 'Reading…' : 'Choose a CSV file'}</span>
            <span className="drop__hint">Up to 5 MB. A date or time column, then numbers. Currency symbols and commas are fine.</span>
          </label>
          <p className="onboard__or">
            No export to hand?{' '}
            <button className="link" onClick={useSample} disabled={busy}>Use the sample</button>: three weeks of hourly numbers from an
            online store, with one real incident in the last part. (<a href={SAMPLE_CSV}>Download it</a> to see the format.)
          </p>
        </section>
      ) : (
        <form className="onboard__step" onSubmit={create} aria-labelledby="step2">
          <h2 id="step2" className="section__title">Who owns each number</h2>
          <p className="onboard__summary">
            <strong>{fileName}</strong>: {preview.rows} rows, {spacing(preview.step_seconds)}
            {preview.start && <>, starting {new Date(preview.start).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}</>}.{' '}
            <button type="button" className="link" onClick={() => setPreview(null)}>Choose another file</button>
          </p>
          <p className="onboard__hint">
            Give each metric a department. Departments decide who can see a number and who confirms how it connects to others.
            Leave a department empty to skip that column.
          </p>
          <datalist id="dept-names">
            {departments.map((d) => (
              <option key={d} value={d} />
            ))}
          </datalist>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Column</th>
                  <th>First values</th>
                  <th>Department</th>
                  <th className="num">Money</th>
                </tr>
              </thead>
              <tbody>
                {preview.columns.map((c) => (
                  <tr key={c.name} className={c.numeric ? undefined : 'is-muted'}>
                    <td>{c.name}</td>
                    <td className="muted">{c.numeric ? c.sample.slice(0, 3).join(', ') : `Skipped: ${c.reason}`}</td>
                    <td>
                      {c.numeric && (
                        <input
                          className="cell-input"
                          list="dept-names"
                          aria-label={`Department for ${c.name}`}
                          value={depts[c.name] ?? ''}
                          onChange={(e) => setDepts((d) => ({ ...d, [c.name]: e.target.value }))}
                          placeholder="Not monitored"
                        />
                      )}
                    </td>
                    <td className="num">
                      {c.numeric && (
                        <input
                          type="radio"
                          name="money"
                          aria-label={`${c.name} is income`}
                          checked={money === c.name}
                          onChange={() => setMoney(c.name)}
                        />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="onboard__hint">Money marks the column that measures income, so Kairo can show what a problem costs.</p>

          <div className="onboard__fields">
            <label className="field">
              <span className="field__label">Company name</span>
              <input value={company} onChange={(e) => setCompany(e.target.value)} maxLength={80} required />
            </label>
            <label className="field">
              <span className="field__label">Your name</span>
              <input value={owner} onChange={(e) => setOwner(e.target.value)} maxLength={60} autoComplete="name" required />
            </label>
            <label className="field">
              <span className="field__label">Choose a password</span>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} autoComplete="new-password" required />
              <span className="field__hint">At least 8 characters. You sign back in as &ldquo;owner&rdquo;.</span>
            </label>
          </div>
          <p className="onboard__note">
            The workspace is private to you and is deleted after 12 hours. Each department gets a lead and an analyst account so you
            can see exactly what they would see; those accounts cannot sign in.
          </p>
          {error && <p className="form__error" role="alert">{error}</p>}
          <button className="btn btn--primary" disabled={busy || !canCreate}>
            {busy ? 'Learning your data…' : `Create workspace with ${assigned} ${assigned === 1 ? 'metric' : 'metrics'}`}
          </button>
        </form>
      )}
      {!preview && error && <p className="form__error" role="alert">{error}</p>}
    </main>
  )
}
