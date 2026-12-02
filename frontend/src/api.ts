// Typed client for the Kairo backend (see docs/api.md). All calls go through the Vite /api proxy.

export type Scope = { role: string; org_node: string; capabilities: string[] }
export type Me = { id: string; name: string; acting_as: string | null; is_admin: boolean; scopes: Scope[] }
export type Person = { id: string; name: string }
export type OrgNode = { id: string; name: string; parent: string | null; lead: Person | null }

export type GraphNode = { id: string; name: string; unit: string; org_node: string; org_name: string }
export type GraphEdge = { from: string; to: string; lag: [number, number]; status: string; provenance: string; validation: string }
export type Graph = { nodes: GraphNode[]; edges: GraphEdge[]; hidden_nodes: number }

export type Confidence = 'High' | 'Medium' | 'Low'
export type IncidentStatus = 'open' | 'acknowledged' | 'actioned' | 'resolved'

export type Evidence = {
  target: { name: string; change_pct: number; direction: 'up' | 'down' }
  root_cause: { name: string; visible: boolean; share_pct: number | null; change_pct: number | null } | null
  chain: string[]
  contributions: { name: string; share_pct: number }[]
  unexplained_pct: number
  confidence: Confidence
  n_metrics_affected: number
  outside_scope: { unit: string; escalated_to: string | null } | null
  notes: string[]
}

export type IncidentMetric = { id: string; name: string; onset: number; z: number; delta_pct: number; kind: string }

export type Incident = {
  id: string
  status: IncidentStatus
  opened_tick: number
  updated_tick: number
  confidence: Confidence
  narrative: string
  narrative_source: 'llm' | 'template'
  evidence: Evidence
  metrics: IncidentMetric[]
  action: { text: string; est_impact_per_tick: number; playbook: string } | null
  owner: { user: string; org_node: string } | null
  escalations: number
  sla_due_tick: number | null
}

export type AuditEntry = {
  id: number
  ts: number
  actor_id: string
  verb: string
  object_type: string
  object_id: string
  payload: Record<string, unknown>
  acting_as_id: string | null
  hash: string
  prev_hash: string
}

export type Snapshot = { tick: number; values: Record<string, number>; incidents: Incident[] }

export type ComparedView = { user: Person; visible: boolean; incident: Incident | null; can_act: boolean }

export type ClientStatus = 'healthy' | 'at_risk' | 'renewal'
export type Client = {
  id: string
  name: string
  segment: string
  region: string
  since: number | null
  share_pct: number
  account_manager: Person | null
  renewal_in_days: number | null
  status: ClientStatus
  risk: string | null
  revenue_24h?: number
  change_pct?: number | null
  trend?: (number | null)[]
}

export type Account = {
  id: string
  name: string
  employee: { id: string; name: string; title: string } | null
  grants: { role: string; org_node: string; org_name: string; capabilities: string[] }[]
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const TOKEN_KEY = 'kairo.token'

export function getToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(t: string | null): void {
  try {
    if (t) sessionStorage.setItem(TOKEN_KEY, t)
    else sessionStorage.removeItem(TOKEN_KEY)
  } catch {
    /* storage unavailable: the session just won't survive a reload */
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const res = await fetch(`/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  if (!res.ok) {
    let detail = res.statusText
    try {
      detail = (await res.json()).detail ?? detail
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, String(detail))
  }
  return res.json() as Promise<T>
}

export const api = {
  login: (user_id: string, password: string) => call<{ token: string; me: Me }>('POST', '/auth/login', { user_id, password }),
  me: () => call<Me>('GET', '/me'),
  org: () => call<OrgNode[]>('GET', '/org'),
  users: () => call<Account[]>('GET', '/users'),
  compare: (incidentId: string) => call<ComparedView[]>('GET', `/incidents/${incidentId}/compare`),
  clients: () => call<{ clients: Client[]; hidden: number }>('GET', '/clients'),
  graph: () => call<Graph>('GET', '/graph'),
  series: (id: string, last = 60) => call<{ metric: string; start: number; values: (number | null)[] }>('GET', `/metrics/${id}/series?last=${last}`),
  incidents: () => call<Incident[]>('GET', '/incidents'),
  ack: (id: string) => call<Incident>('POST', `/incidents/${id}/ack`),
  approve: (id: string, note = '') => call<Incident>('POST', `/incidents/${id}/actions`, { note }),
  feedback: (id: string, verdict: 'correct' | 'wrong' | 'partial') => call<{ ok: string }>('POST', `/incidents/${id}/feedback`, { verdict }),
  viewAs: (user_id: string) => call<{ token: string; me: Me }>('POST', `/view-as/${user_id}`),
  endViewAs: () => call<{ token: string; me: Me }>('DELETE', '/view-as'),
  audit: () => call<{ intact: boolean; entries: AuditEntry[] }>('GET', '/audit'),
  scenarios: () => call<string[]>('GET', '/sim/scenarios'),
  inject: (scenario: string) => call<{ scenario: string; at_tick: number }>('POST', '/sim/inject', { scenario }),
  advance: (ticks: number) => call<{ tick: number }>('POST', '/sim/advance', { ticks }),
}

export function eventsUrl(): string {
  return `/api/events?token=${encodeURIComponent(getToken() ?? '')}`
}
