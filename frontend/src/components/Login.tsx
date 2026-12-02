import { useState } from 'react'
import { api, type Me } from '../api'

// Demo people from data/templates/supply_chain.yaml. Shown so judges see the access model up front.
const PEOPLE = [
  { id: 'ceo', name: 'Casey', role: 'CEO', scope: 'Sees the whole company and can view as anyone' },
  { id: 'proc_mgr', name: 'Priya', role: 'Procurement manager', scope: 'Sees Procurement' },
  { id: 'ops_mgr', name: 'Omar', role: 'Operations manager', scope: 'Sees Operations and Production' },
  { id: 'sales_mgr', name: 'Sam', role: 'Sales manager', scope: 'Sees Sales and approves its actions' },
  { id: 'sales_an', name: 'Asha', role: 'Sales analyst', scope: 'Sees Sales, read-only' },
]

export function Login({ onSignedIn }: { onSignedIn: (token: string, me: Me) => void }) {
  const [userId, setUserId] = useState('ceo')
  const [password, setPassword] = useState('demo')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const r = await api.login(userId, password)
      onSignedIn(r.token, r.me)
    } catch (err) {
      setError(err instanceof Error && err.message.includes('credentials') ? 'That password is wrong for this person.' : `Can't reach the Kairo server. Is the backend running on port 8000?`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login">
      <section className="login__intro">
        <div className="brand brand--large">
          <span className="brand__mark" aria-hidden>
            <svg viewBox="0 0 32 32" width="30" height="30">
              <path d="M7 22 L13.5 14 L18.5 18 L25 9" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="25" cy="9" r="2.8" className="brand__dot" />
            </svg>
          </span>
          <span className="brand__name">Kairo</span>
        </div>
        <h1 className="login__title">When a number moves, see why, and who should act.</h1>
        <p className="login__lede">
          Kairo watches every department&rsquo;s metrics, traces a change back through the business to where it started, and
          explains it to each person using only what they are allowed to see.
        </p>
      </section>

      <form className="login__form" onSubmit={submit}>
        <fieldset>
          <legend className="login__legend">Sign in as</legend>
          <div className="people">
            {PEOPLE.map((p) => (
              <label key={p.id} className={`person${userId === p.id ? ' is-current' : ''}`}>
                <input type="radio" name="user" value={p.id} checked={userId === p.id} onChange={() => setUserId(p.id)} />
                <span className="person__who">
                  {p.name} <span className="person__role">{p.role}</span>
                </span>
                <span className="person__scope">{p.scope}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="field">
          <span className="field__label">Password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
          <span className="field__hint">Every demo account uses the password &ldquo;demo&rdquo;.</span>
        </label>
        {error && <p className="form__error" role="alert">{error}</p>}
        <button className="btn btn--primary btn--wide" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </main>
  )
}
