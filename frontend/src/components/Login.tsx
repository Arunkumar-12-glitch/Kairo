import { useEffect, useState } from 'react'
import { api, ApiError, type Me, type WorkspaceSummary } from '../api'
import { firstName, titleOf } from '../people'
import { Onboarding } from './Onboarding'

type Props = { onSignedIn: (token: string, me: Me) => void }

function Brand() {
  return (
    <div className="brand brand--large">
      <span className="brand__mark" aria-hidden>
        <svg viewBox="0 0 32 32" width="30" height="30">
          <path d="M7 22 L13.5 14 L18.5 18 L25 9" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="25" cy="9" r="2.8" className="brand__dot" />
        </svg>
      </span>
      <span className="brand__name">Kairo</span>
    </div>
  )
}

// A private uploaded workspace is opened with ?workspace=<id>; demo workspaces are listed.
function linkedWorkspace(): string | null {
  try {
    return new URLSearchParams(window.location.search).get('workspace')
  } catch {
    return null
  }
}

export function Login({ onSignedIn }: Props) {
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[] | null>(null)
  const [wsId, setWsId] = useState<string | null>(linkedWorkspace())
  const [userId, setUserId] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [onboarding, setOnboarding] = useState(false)

  useEffect(() => {
    const linked = linkedWorkspace()
    let timer: number | undefined
    let tries = 0
    let stopped = false
    // The server learns every company's history when it starts, so keep trying for a while.
    const load = () => {
      ;(linked ? api.workspacePublic(linked).then((w) => [w]) : api.workspaces())
        .then((ws) => {
          if (stopped) return
          setError(null)
          setWorkspaces(ws)
          const first = ws[0]
          if (first) {
            setWsId(first.id)
            setUserId(first.people[0]?.id ?? (first.kind === 'upload' ? 'owner' : ''))
            if (first.people.length) setPassword('demo')
          }
        })
        .catch((e) => {
          if (stopped) return
          if (linked && e instanceof ApiError && e.status === 404) {
            setWorkspaces([])
            setError('That workspace link has expired or does not exist.')
            return
          }
          tries += 1
          setError(tries < 3 ? null : "Can't reach the Kairo server yet. Retrying…")
          timer = window.setTimeout(load, Math.min(5000, 800 * tries))
        })
    }
    load()
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [])

  const ws = workspaces?.find((w) => w.id === wsId) ?? null

  function pickWorkspace(w: WorkspaceSummary) {
    setWsId(w.id)
    setUserId(w.people[0]?.id ?? '')
    setError(null)
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const r = await api.login(wsId, userId, password)
      onSignedIn(r.token, r.me)
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 401
          ? 'That password is wrong for this person.'
          : err instanceof ApiError && err.status === 429
            ? err.message.charAt(0).toUpperCase() + err.message.slice(1) + '.'
            : "Can't reach the Kairo server. Is the backend running?",
      )
    } finally {
      setBusy(false)
    }
  }

  if (onboarding) return <Onboarding onCancel={() => setOnboarding(false)} onSignedIn={onSignedIn} />

  return (
    <main className="login">
      <section className="login__intro">
        <Brand />
        <h1 className="login__title">When a number moves, find out why, and tell each person only what they may know.</h1>
        <p className="login__lede">
          Kairo traces a change back through the business to the department where it started, names who should act, and
          explains it to every person using only the data they are allowed to see.
        </p>
        <ul className="login__points">
          <li>Departments confirm how their numbers connect. Kairo suggests the links from the data.</li>
          <li>Each explanation is built from scratch for its reader. Hidden numbers never leave the server.</li>
          <li>Works on any business: pick a demo company, or bring a CSV of your own metrics.</li>
        </ul>
      </section>

      <div className="login__side">
        {workspaces && workspaces.length > 1 && (
          <div className="companies" role="radiogroup" aria-label="Company">
            {workspaces.map((w) => (
              <button
                key={w.id}
                type="button"
                role="radio"
                aria-checked={w.id === wsId}
                className={`company${w.id === wsId ? ' is-current' : ''}`}
                onClick={() => pickWorkspace(w)}
              >
                <span className="company__name">{w.name}</span>
                <span className="company__sector">{w.sector}</span>
              </button>
            ))}
          </div>
        )}

        <form className="login__form" onSubmit={submit} aria-busy={!workspaces}>
          {!workspaces && !error && <p className="login__about">Connecting to Kairo…</p>}
          {ws?.description && <p className="login__about">{ws.description}</p>}
          {ws && ws.people.length > 0 ? (
            <fieldset>
              <legend className="login__legend">Sign in as</legend>
              <div className="people">
                {ws.people.map((p) => (
                  <label key={p.id} className={`person${userId === p.id ? ' is-current' : ''}`}>
                    <input type="radio" name="user" value={p.id} checked={userId === p.id} onChange={() => setUserId(p.id)} />
                    <span className="person__who">
                      {firstName(p.name)} <span className="person__role">{titleOf(p.name)}</span>
                    </span>
                    <span className="person__scope">{p.scope}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ) : ws ? (
            <label className="field">
              <span className="field__label">Account</span>
              <input value={userId} onChange={(e) => setUserId(e.target.value)} autoComplete="username" />
              <span className="field__hint">The person who uploaded the data signs in as &ldquo;owner&rdquo;.</span>
            </label>
          ) : null}
          <label className="field">
            <span className="field__label">Password</span>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
            {ws && ws.people.length > 0 && <span className="field__hint">Every demo account uses the password &ldquo;demo&rdquo;.</span>}
          </label>
          {error && <p className="form__error" role="alert">{error}</p>}
          <button className="btn btn--primary btn--wide" disabled={busy || !ws}>
            {busy ? 'Signing in…' : ws ? `Sign in to ${ws.name}` : 'Sign in'}
          </button>
        </form>

        <div className="login__own">
          <span>Have your own metrics?</span>
          <button className="link" onClick={() => setOnboarding(true)}>Try Kairo on your data</button>
        </div>
      </div>
    </main>
  )
}
