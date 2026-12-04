// One person: who they are, their roles, what those roles add up to, and the admin actions (roles, disable,
// reset link, view as them, check a permission).
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, getRouteApi, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { ApiError, api, call } from '../../api/client'
import { departmentsAdminQuery, memberQuery, permissionsQuery, rolesQuery } from '../../api/queries'
import { can, refreshSession, useSession } from '../../api/session'
import { ago, dateTime } from '../../lib/format'
import { KpiRow, Button, PageHeader, InlineAlert, PageBody, Panel, SelectField, Skeleton , Table } from '../../ui'
import { invalidatePeople } from './invalidatePeople'
import { CopyLink } from './People'
import a from './admin.module.css'

const route = getRouteApi('/app/people/$id')

function Explain({ userId }: { userId: string }) {
  const units = useQuery(departmentsAdminQuery)
  const catalog = useQuery(permissionsQuery)
  const [permission, setPermission] = useState('problems.act')
  const [unit, setUnit] = useState('')
  const result = useQuery({
    queryKey: ['people', 'explain', userId, permission, unit],
    queryFn: () => call(api.GET('/api/v1/access/explain', {
      params: { query: { user_id: userId, permission, ...(unit ? { unit_id: unit } : {}) } },
    })),
  })
  return (
    <div className={a.form}>
      <SelectField label="Can they" value={permission} onChange={setPermission}
        options={(catalog.data ?? []).map((p) => ({ value: p.key, label: p.description.charAt(0).toLowerCase() + p.description.slice(1) }))} />
      <SelectField label="In" value={unit} onChange={setUnit}
        options={[{ value: '', label: 'Anywhere in the company' }, ...(units.data ?? []).map((u) => ({ value: u.id, label: `${' '.repeat(Math.max(0, u.depth) * 2)}${u.name}` }))]} />
      {result.data && (
        <InlineAlert tone={result.data.allowed ? 'info' : 'warning'} title={result.data.allowed ? 'Yes' : 'No'}>
          {result.data.reason}
        </InlineAlert>
      )}
    </div>
  )
}

export function Member() {
  const { id } = route.useParams()
  const session = useSession()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const q = useQuery(memberQuery(id))
  const roles = useQuery(rolesQuery)
  const units = useQuery(departmentsAdminQuery)
  const catalog = useQuery(permissionsQuery)
  const [role, setRole] = useState('')
  const [unit, setUnit] = useState('')
  const admin = can(session, 'members.manage')
  const done = () => invalidatePeople(queryClient)
  const addRole = useMutation({
    mutationFn: () => call(api.POST('/api/v1/members/{user_id}/assignments', { params: { path: { user_id: id } },
      body: { role_id: role || (roles.data?.find((r) => r.key === 'viewer')?.id ?? ''), unit_id: unit || (units.data?.[0]?.id ?? '') } })),
    onSuccess: done,
  })
  const removeRole = useMutation({
    mutationFn: (aid: string) => call(api.DELETE('/api/v1/members/{user_id}/assignments/{assignment_id}',
      { params: { path: { user_id: id, assignment_id: aid } } })),
    onSuccess: done,
  })
  const setStatus = useMutation({
    mutationFn: (status: 'active' | 'disabled') => call(api.PATCH('/api/v1/members/{user_id}', { params: { path: { user_id: id } }, body: { status } })),
    onSuccess: done,
  })
  const resetLink = useMutation({ mutationFn: () => call(api.POST('/api/v1/members/{user_id}/reset-link', { params: { path: { user_id: id } } })) })
  const renew = useMutation({ mutationFn: () => call(api.POST('/api/v1/invitations/{user_id}/renew', { params: { path: { user_id: id } } })) })
  const revoke = useMutation({
    mutationFn: () => call(api.DELETE('/api/v1/invitations/{user_id}', { params: { path: { user_id: id } } })),
    onSuccess: async () => { done(); await navigate({ to: '/people' }) },
  })
  const viewAs = useMutation({
    mutationFn: () => call(api.POST('/api/v1/auth/view-as', { body: { user_id: id } })),
    onSuccess: async () => {
      await refreshSession(queryClient)
      await queryClient.resetQueries({ predicate: (q) => q.queryKey[0] !== 'session' })
      await navigate({ to: '/p/$slug', params: { slug: 'overview' } })
    },
  })
  const anyError = [addRole, removeRole, setStatus, resetLink, renew, revoke, viewAs].map((m) => m.error).find((e) => e instanceof ApiError) as ApiError | undefined

  if (q.error instanceof ApiError && q.error.status === 404) {
    return <><PageHeader title="This person isn't available" /><PageBody><Link to="/people">Back to people</Link></PageBody></>
  }
  const m = q.data
  if (!m) return <><PageHeader title={<Skeleton height={32} width="30%" />} /><PageBody><Skeleton height={200} /></PageBody></>
  const describe = new Map((catalog.data ?? []).map((p) => [p.key, p.description]))
  const isMe = m.id === session.user.id
  return (
    <>
      <PageHeader
        breadcrumb={<><Link to="/people">People</Link> / {m.name}</>}
        title={m.name}
        description={<>{m.email}{m.title ? ` · ${m.title}` : ''}</>}
        actions={admin && !isMe && m.status === 'active' && !session.viewing_as
          ? <Button onPress={() => viewAs.mutate()} isPending={viewAs.isPending}>See Kairo as {m.name.split(' ')[0]}</Button>
          : undefined}
      />
      <PageBody>
        <KpiRow label="Account summary" items={[
          { label: 'Status', value: m.status === 'active' ? 'Active' : m.status === 'invited' ? 'Invited' : 'Disabled' },
          { label: 'Last active', value: m.last_seen_at ? ago(m.last_seen_at) : 'Never' },
          { label: 'Leads', value: m.leads.length ? m.leads.map((l) => l.name).join(', ') : 'No department' },
        ]} />
        {anyError && <div style={{ marginBottom: 'var(--space-6)' }}><InlineAlert tone="error">{anyError.message}</InlineAlert></div>}
        <div className={a.cols}>
          <div className={a.stack}>
            <Panel id="roles" title="Roles">
              <Table>
                <thead><tr><th scope="col">Role</th><th scope="col">In</th><th scope="col">Since</th>{admin && <th scope="col"><span className="visually-hidden">Actions</span></th>}</tr></thead>
                <tbody>
                  {m.assignments.map((x) => (
                    <tr key={x.id}>
                      <td className={a.strong}>{x.role_name}</td>
                      <td>{x.unit_name}</td>
                      <td>{x.expires_at ? `until ${dateTime(x.expires_at)}` : 'Ongoing'}</td>
                      {admin && <td><Button size="s" variant="quiet" isPending={removeRole.isPending && removeRole.variables === x.id} onPress={() => removeRole.mutate(x.id)}>Remove<span className="visually-hidden"> {x.role_name} in {x.unit_name}</span></Button></td>}
                    </tr>
                  ))}
                </tbody>
              </Table>
              {admin && (
                <div className={a.toolbar}>
                  <SelectField label="Add role" value={role || (roles.data?.find((r) => r.key === 'viewer')?.id ?? '')} onChange={setRole}
                    options={(roles.data ?? []).map((r) => ({ value: r.id, label: r.name }))} />
                  <SelectField label="In" value={unit || (units.data?.[0]?.id ?? '')} onChange={setUnit}
                    options={(units.data ?? []).map((u) => ({ value: u.id, label: `${' '.repeat(Math.max(0, u.depth) * 2)}${u.name}` }))} />
                  <Button onPress={() => addRole.mutate()} isPending={addRole.isPending}>Add</Button>
                </div>
              )}
            </Panel>
            <Panel id="access" title="What they can do">
              {m.access.length === 0 ? <p className={a.muted}>Nothing yet: they have no roles.</p> : (
                <Table>
                  <thead><tr><th scope="col">Department</th><th scope="col">Permissions</th></tr></thead>
                  <tbody>
                    {m.access.map((u) => (
                      <tr key={u.unit_id}><td className={a.strong}>{u.unit_name}</td><td>{u.permissions.map((p) => describe.get(p) ?? p).join('; ')}</td></tr>
                    ))}
                  </tbody>
                </Table>
              )}
            </Panel>
          </div>
          <div className={a.stack}>
            {(admin || isMe) && <Panel id="explain" title="Check access"><Explain userId={m.id} /></Panel>}
            {admin && !isMe && (
              <Panel id="account" title="Account">
                <div className={a.form}>
                  {m.status === 'invited' ? (
                    renew.data ? <CopyLink url={renew.data.url} note="The old link no longer works." /> : (
                      <div className={a.actions}>
                        <Button onPress={() => renew.mutate()} isPending={renew.isPending}>New invitation link</Button>
                        <Button variant="danger" onPress={() => revoke.mutate()} isPending={revoke.isPending}>Revoke invitation</Button>
                      </div>
                    )
                  ) : (
                    <>
                      {m.status === 'active' && (resetLink.data
                        ? <CopyLink url={resetLink.data.url} note={`They can set a new password with this link until ${dateTime(resetLink.data.expires_at)}.`} />
                        : <div><Button onPress={() => resetLink.mutate()} isPending={resetLink.isPending}>{m.can_sign_in ? 'Create a password reset link' : 'Create a link to set a password'}</Button></div>)}
                      <div>
                        {m.status === 'active'
                          ? <Button variant="danger" onPress={() => setStatus.mutate('disabled')} isPending={setStatus.isPending}>Disable account</Button>
                          : <Button onPress={() => setStatus.mutate('active')} isPending={setStatus.isPending}>Enable account</Button>}
                        <p className={a.muted} style={{ marginTop: 'var(--space-3)' }}>Disabling signs them out everywhere. Their history stays.</p>
                      </div>
                    </>
                  )}
                </div>
              </Panel>
            )}
          </div>
        </div>
      </PageBody>
    </>
  )
}
