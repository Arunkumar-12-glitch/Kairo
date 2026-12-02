import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, getToken, setToken, type Me, type WorkspaceInfo } from './api'
import { useKairo } from './useKairo'
import { focusOf, fmtUnit, fmtValue } from './format'
import { Login } from './components/Login'
import { Sidebar, TopBar, type View } from './components/TopBar'
import { LaneGraph } from './components/LaneGraph'
import { IncidentPanel } from './components/IncidentPanel'
import { AuditView } from './components/AuditView'
import { Overview } from './components/Overview'
import { ClientsView } from './components/ClientsView'
import { CompareView } from './components/CompareView'
import { LineChart } from './components/LineChart'
import { LinksView } from './components/LinksView'
import { WorkspaceContext, timeFmt } from './workspace'

export default function App() {
  const [token, setTok] = useState<string | null>(getToken())
  const [me, setMe] = useState<Me | null>(null)

  useEffect(() => {
    if (!token || me) return
    api.me().then(setMe).catch(() => {
      setToken(null)
      setTok(null)
    })
  }, [token, me])

  const signIn = (t: string, m: Me) => {
    setToken(t)
    setTok(t)
    setMe(m)
  }
  const signOut = () => {
    setToken(null)
    setTok(null)
    setMe(null)
  }

  if (!token) return <Login onSignedIn={signIn} />
  if (!me) return <div className="boot" aria-busy="true" />
  return <Workspace key={token} token={token} me={me} onSwitch={signIn} onSignOut={signOut} />
}

function Workspace({ token, me, onSwitch, onSignOut }: { token: string; me: Me; onSwitch: (t: string, m: Me) => void; onSignOut: () => void }) {
  const [info, setInfo] = useState<WorkspaceInfo | null>(null)
  const refresh = useCallback(() => {
    api.workspace().then(setInfo).catch(() => undefined)
  }, [])
  useEffect(refresh, [refresh])
  const ctx = useMemo(() => ({ info, refresh }), [info, refresh])
  if (!info) return <div className="boot" aria-busy="true" />
  return (
    <WorkspaceContext.Provider value={ctx}>
      <Shell token={token} me={me} info={info} onSwitch={onSwitch} onSignOut={onSignOut} refresh={refresh} />
    </WorkspaceContext.Provider>
  )
}

type ShellProps = { token: string; me: Me; info: WorkspaceInfo; onSwitch: (t: string, m: Me) => void; onSignOut: () => void; refresh: () => void }

function Shell({ token, me, info, onSwitch, onSignOut, refresh }: ShellProps) {
  const live = useKairo(token, refresh)
  // A fresh upload starts on its suggested links: nothing can be traced until some are confirmed.
  const [view, setView] = useState<View>(info.kind === 'upload' && info.pending_links > 0 && !me.acting_as ? 'links' : 'overview')
  const [incidentId, setIncidentId] = useState<string | null>(null)
  const [metricId, setMetricId] = useState<string | null>(null)
  const [comparing, setComparing] = useState<string | null>(null)

  const canAudit = !me.acting_as && me.scopes.some((s) => s.capabilities.includes('export'))
  const canCompare = me.is_admin && !me.acting_as
  const active = live.incidents.filter((i) => i.status !== 'resolved')
  const current = live.incidents.find((i) => i.id === incidentId) ?? active[0] ?? null
  const focus = useMemo(() => focusOf(current, live.graph), [current, live.graph])
  // People and client lists refetch whenever an incident opens, changes owner or closes.
  const incidentKey = live.incidents.map((i) => `${i.id}:${i.status}:${i.escalations}`).join('|')

  async function viewAs(userId: string | null) {
    const r = userId ? await api.viewAs(userId) : await api.endViewAs()
    onSwitch(r.token, r.me)
  }

  const selected = live.graph?.nodes.find((n) => n.id === metricId) ?? null
  const time = timeFmt(info)
  const shown: View = (view === 'audit' && !canAudit) || (view === 'clients' && !info.has_clients) ? 'overview' : view

  // Pending link counts depend on who is looking and on decisions made elsewhere.
  useEffect(refresh, [refresh, live.graph])

  return (
    <div className="shell">
      <Sidebar view={shown} onView={setView} canAudit={canAudit} openCount={active.length} />
      <div className="app">
        <TopBar
          me={me}
          connected={live.connected}
          finished={live.finished}
          tick={live.tick}
          onViewAs={viewAs}
          onSignOut={onSignOut}
        />
        {shown === 'audit' ? (
          <AuditView />
        ) : shown === 'links' ? (
          <LinksView org={live.org} readOnly={!!me.acting_as} />
        ) : shown === 'clients' ? (
          <ClientsView org={live.org} refreshKey={incidentKey} />
        ) : shown === 'overview' ? (
          <Overview
            me={me}
            live={live}
            refreshKey={incidentKey}
            onOpen={setView}
            onReview={(id) => {
              setIncidentId(id)
              setView('map')
            }}
          />
        ) : (
          <div className="workspace">
            <main className="canvas" aria-label="Cause map">
              {live.graph ? (
                live.graph.nodes.length ? (
                  <LaneGraph
                    graph={live.graph}
                    org={live.org}
                    values={live.values}
                    history={live.history}
                    baseline={live.baseline}
                    focus={focus}
                    selected={metricId}
                    onSelect={setMetricId}
                  />
                ) : (
                  <p className="canvas__empty">No metrics are assigned to your part of the organisation yet.</p>
                )
              ) : (
                <p className="canvas__empty" aria-busy="true">Loading the cause map…</p>
              )}
              {selected && (
                <div className="detail" role="dialog" aria-label={`${selected.name} detail`}>
                  <div className="detail__head">
                    <span className="detail__name">{selected.name}</span>
                    <span className="detail__owner">{selected.org_name}</span>
                    <button className="detail__close" aria-label="Close" onClick={() => setMetricId(null)}>×</button>
                  </div>
                  <div className="detail__value">
                    {fmtValue(live.values[selected.id], selected.unit)} <span className="metric__unit">{fmtUnit(selected.unit)}</span>
                  </div>
                  <LineChart
                    values={live.history[selected.id] ?? []}
                    start={live.tick - (live.history[selected.id]?.length ?? 0) + 1}
                    unit={selected.unit}
                    name={selected.name}
                    baseline={live.baseline[selected.id]}
                    tone={focus.rootId === selected.id ? 'root' : focus.affected[selected.id] !== undefined ? 'ripple' : 'normal'}
                    height={150}
                  />
                  <p className="detail__caption">
                    Last {time.duration(live.history[selected.id]?.length ?? 0)}
                    {live.baseline[selected.id] && <>. Normal is about {fmtValue(live.baseline[selected.id].normal, selected.unit)}</>}
                  </p>
                </div>
              )}
            </main>
            <IncidentPanel
              incidents={live.incidents}
              selectedId={current?.id ?? null}
              onSelect={setIncidentId}
              tick={live.tick}
              readOnly={!!me.acting_as}
              onUpdated={live.upsert}
              canSimulate={me.is_admin && !me.acting_as && info.scenarios.length > 0}
              onLinks={() => setView('links')}
              tracing={live.graph ? live.graph.edges.some((e) => e.status === 'approved') : true}
              onCompare={canCompare ? setComparing : undefined}
            />
          </div>
        )}
        {comparing && <CompareView incidentId={comparing} org={live.org} onClose={() => setComparing(null)} />}
      </div>
    </div>
  )
}
