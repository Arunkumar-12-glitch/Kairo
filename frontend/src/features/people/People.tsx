// People: members and invitations, departments and their leads, and roles. Admins change things here; everyone
// else with org.view sees the people and departments they work with.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Outlet } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'
import { Form } from 'react-aria-components'

import { ApiError, type Schemas, api, call } from '../api/client'
import {
  type DepartmentAdmin, type Member, type Role, departmentsAdminQuery, membersQuery, permissionsQuery, rolesQuery,
} from '../api/queries'
import { can, useSession } from '../api/session'
import { ago, dateTime } from '../domain/format'
import { Button, Dialog, FieldHeader, InlineAlert, PageBody, Section, SelectField, Skeleton, TabNav, TextField } from '../ui'
import { invalidatePeople } from '../domain/people'
import a from './admin.module.css'

export function CopyLink({ url, note }: { url: string; note: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <div className={a.form}>
      <InlineAlert title="Send them this link">{note}</InlineAlert>
      <p className={a.code}>{url}</p>
      <div className={a.actions}>
        <Button variant="primary" onPress={async () => { await navigator.clipboard.writeText(url); setCopied(true) }}>
          {copied ? 'Copied' : 'Copy link'}
        </Button>
        {copied && <span role="status" className={a.muted}>Copied to the clipboard.</span>}
      </div>
    </div>
  )
}

function unitOptions(units: DepartmentAdmin[]) {
  return units.map((u) => ({ value: u.id, label: `${' '.repeat(Math.max(0, u.depth) * 2)}${u.name}` }))
}

function roleOptions(roles: Role[], session: ReturnType<typeof useSession>) {
  const owner = session.permissions.includes('roles.manage') // owners and admins
  return roles.filter((r) => owner || r.key !== 'owner').map((r) => ({ value: r.id, label: r.name }))
}

function InviteDialog({ isOpen, onOpenChange }: { isOpen: boolean; onOpenChange: (o: boolean) => void }) {
  const session = useSession()
  const queryClient = useQueryClient()
  const units = useQuery(departmentsAdminQuery)
  const roles = useQuery(rolesQuery)
  const [form, setForm] = useState({ email: '', name: '', role_id: '', unit_id: '' })
  const invite = useMutation({
    mutationFn: (body: Schemas['InviteIn']) => call(api.POST('/api/v1/invitations', { body })),
    onSuccess: () => invalidatePeople(queryClient),
  })
  const error = invite.error instanceof ApiError ? invite.error : null
  const viewer = roles.data?.find((r) => r.key === 'viewer')?.id ?? ''
  const root = units.data?.find((u) => u.parent_id === null)?.id ?? ''
  const role = form.role_id || viewer
  const unit = form.unit_id || root
  const close = (open: boolean) => {
    onOpenChange(open)
    if (!open) { invite.reset(); setForm({ email: '', name: '', role_id: '', unit_id: '' }) }
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    invite.mutate({ ...form, role_id: role, unit_id: unit })
  }
  return (
    <Dialog title={invite.data ? `${invite.data.member.name} is invited` : 'Invite someone'} isOpen={isOpen} onOpenChange={close}>
      {invite.data ? (
        <>
          <CopyLink url={invite.data.link.url} note={`The link works once and expires ${dateTime(invite.data.link.expires_at)}. Kairo doesn't send email, so share it through your usual channel.`} />
          <div className={a.actions}><Button onPress={() => close(false)}>Done</Button></div>
        </>
      ) : (
        <Form onSubmit={submit} className={a.form} validationErrors={error?.fieldErrors}>
          {error && Object.keys(error.fieldErrors).length === 0 && <InlineAlert tone="error">{error.message}</InlineAlert>}
          <TextField label="Name" name="name" value={form.name} onChange={(v) => setForm((f) => ({ ...f, name: v }))} isRequired autoFocus maxLength={80} />
          <TextField label="Work email" name="email" type="email" value={form.email} onChange={(v) => setForm((f) => ({ ...f, email: v }))} isRequired />
          <SelectField label="Role" value={role} onChange={(v) => setForm((f) => ({ ...f, role_id: v }))}
            options={roleOptions(roles.data ?? [], session)} description="What they can do. You can add more roles later." />
          <SelectField label="Department" value={unit} onChange={(v) => setForm((f) => ({ ...f, unit_id: v }))}
            options={unitOptions(units.data ?? [])} description="Where the role applies: this department and everything inside it." />
          <div className={a.actions}>
            <Button type="submit" variant="primary" isPending={invite.isPending}>Create invitation</Button>
            <Button variant="quiet" onPress={() => close(false)}>Cancel</Button>
          </div>
        </Form>
      )}
    </Dialog>
  )
}

const STATUS_BADGE = { active: a.badgeGood, invited: a.badgeWarn, disabled: a.badgeBad }
const STATUS_TEXT = { active: 'Active', invited: 'Invited', disabled: 'Disabled' }

export function MembersTab() {
  const session = useSession()
  const members = useQuery(membersQuery)
  const [inviting, setInviting] = useState(false)
  const [filter, setFilter] = useState('')
  const admin = can(session, 'members.manage')
  const rows = (members.data ?? []).filter((m: Member) =>
    !filter || `${m.name} ${m.email} ${m.title ?? ''}`.toLowerCase().includes(filter.toLowerCase()))
  return (
    <Section id="members" title="Members" meta={members.data ? String(members.data.length) : undefined}>
      <div className={a.toolbar}>
        <TextField label="Find a person" value={filter} onChange={setFilter} placeholder="Name or email" />
        {admin && <Button variant="primary" onPress={() => setInviting(true)}>Invite someone</Button>}
      </div>
      {!members.data ? <Skeleton height={200} /> : (
        <table className={a.table}>
          <thead><tr><th scope="col">Name</th><th scope="col">Roles</th><th scope="col">Status</th><th scope="col">Last active</th></tr></thead>
          <tbody>
            {rows.map((m) => (
              <tr key={m.id}>
                <td><Link to="/people/$id" params={{ id: m.id }}>{m.name}</Link><span className={a.sub}>{m.email}</span></td>
                <td>{m.assignments.map((x) => <span key={x.id} className={a.sub}>{x.role_name} in {x.unit_name}</span>)}</td>
                <td><span className={STATUS_BADGE[m.status]}>{STATUS_TEXT[m.status]}</span>
                  {m.status === 'invited' && m.invite_expires_at && <span className={a.sub}>link expires {dateTime(m.invite_expires_at)}</span>}</td>
                <td>{m.last_seen_at ? ago(m.last_seen_at) : m.can_sign_in ? 'Never' : 'No password yet'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {rows.length === 0 && members.data && <p className={a.muted}>Nobody matches "{filter}".</p>}
      {admin && <InviteDialog isOpen={inviting} onOpenChange={setInviting} />}
    </Section>
  )
}

function DepartmentDialog({ dept, units, onClose }: { dept: DepartmentAdmin | 'new' | null; units: DepartmentAdmin[]; onClose: () => void }) {
  const queryClient = useQueryClient()
  const members = useQuery(membersQuery)
  const editing = dept && dept !== 'new' ? dept : null
  const [name, setName] = useState(editing?.name ?? '')
  const [parent, setParent] = useState(editing?.parent_id ?? units.find((u) => u.parent_id === null)?.id ?? '')
  const [lead, setLead] = useState(editing?.lead?.id ?? '')
  const save = useMutation({
    mutationFn: () => editing
      ? call(api.PATCH('/api/v1/departments/{unit_id}', { params: { path: { unit_id: editing.id } },
        body: { name, lead_user_id: lead || null, ...(editing.parent_id ? { parent_id: parent } : {}) } }))
      : call(api.POST('/api/v1/departments', { body: { name, parent_id: parent || null, lead_user_id: lead || null } })),
    onSuccess: () => { invalidatePeople(queryClient); onClose() },
  })
  const remove = useMutation({
    mutationFn: () => call(api.DELETE('/api/v1/departments/{unit_id}', { params: { path: { unit_id: (editing as DepartmentAdmin).id } } })),
    onSuccess: () => { invalidatePeople(queryClient); onClose() },
  })
  const err = (save.error ?? remove.error) instanceof ApiError ? (save.error ?? remove.error) as ApiError : null
  const descendants = (id: string): Set<string> => {
    const out = new Set([id])
    let grew = true
    while (grew) { grew = false; for (const u of units) if (u.parent_id && out.has(u.parent_id) && !out.has(u.id)) { out.add(u.id); grew = true } }
    return out
  }
  const blocked = editing ? descendants(editing.id) : new Set<string>()
  const people = (members.data ?? []).filter((m) => m.status === 'active')
  return (
    <Dialog title={editing ? `Edit ${editing.name}` : 'Add a department'} isOpen={dept !== null} onOpenChange={(o) => { if (!o) onClose() }}>
      <Form className={a.form} onSubmit={(e) => { e.preventDefault(); save.mutate() }} validationErrors={err?.fieldErrors}>
        {err && Object.keys(err.fieldErrors).length === 0 && <InlineAlert tone="error">{err.message}</InlineAlert>}
        <TextField label="Name" name="name" value={name} onChange={setName} isRequired maxLength={80} autoFocus />
        {(!editing || editing.parent_id) && (
          <SelectField label="Inside" value={parent} onChange={setParent}
            options={unitOptions(units.filter((u) => !blocked.has(u.id)))} />
        )}
        <SelectField label="Lead" value={lead} onChange={setLead}
          options={[{ value: '', label: 'No lead' }, ...people.map((m) => ({ value: m.id, label: m.name }))]}
          description="Problems that start in this department go to its lead. Without one, they go to the lead above." />
        <div className={a.actions}>
          <Button type="submit" variant="primary" isPending={save.isPending}>{editing ? 'Save' : 'Add department'}</Button>
          <Button variant="quiet" onPress={onClose}>Cancel</Button>
          {editing && editing.parent_id && (
            <Button variant="danger" isPending={remove.isPending} isDisabled={editing.members + editing.metrics > 0}
              onPress={() => remove.mutate()}>Delete</Button>
          )}
        </div>
        {editing && editing.parent_id && editing.members + editing.metrics > 0 && (
          <p className={a.muted}>To delete it, first move its {editing.members} people and {editing.metrics} metrics elsewhere.</p>
        )}
      </Form>
    </Dialog>
  )
}

export function DepartmentsTab() {
  const session = useSession()
  const units = useQuery(departmentsAdminQuery)
  const [open, setOpen] = useState<DepartmentAdmin | 'new' | null>(null)
  const admin = can(session, 'members.manage')
  return (
    <Section id="departments" title="Departments" meta={units.data ? String(units.data.length) : undefined}>
      {admin && <div className={a.toolbar}><span /><Button variant="primary" onPress={() => setOpen('new')}>Add a department</Button></div>}
      {!units.data ? <Skeleton height={200} /> : (
        <table className={a.table}>
          <thead><tr><th scope="col">Department</th><th scope="col">Lead</th><th scope="col">People</th><th scope="col">Metrics</th>{admin && <th scope="col"><span className="visually-hidden">Actions</span></th>}</tr></thead>
          <tbody>
            {units.data.map((u) => (
              <tr key={u.id}>
                <td><span className={a.strong} style={{ paddingLeft: `${Math.max(0, u.depth) * 20}px` }}>{u.name}</span>
                  {u.parent_id === null && <span className={a.sub} style={{ paddingLeft: 0 }}>The whole company</span>}</td>
                <td>{u.lead?.name ?? <span className={a.muted}>None</span>}</td>
                <td className="num">{u.members}</td>
                <td className="num">{u.metrics}</td>
                {admin && <td><Button size="s" variant="quiet" onPress={() => setOpen(u)}>Edit<span className="visually-hidden"> {u.name}</span></Button></td>}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {open !== null && units.data && <DepartmentDialog key={open === 'new' ? 'new' : open.id} dept={open} units={units.data} onClose={() => setOpen(null)} />}
    </Section>
  )
}

function RoleDialog({ role, onClose }: { role: Role | 'new' | null; onClose: () => void }) {
  const queryClient = useQueryClient()
  const catalog = useQuery(permissionsQuery)
  const roles = useQuery(rolesQuery)
  const editing = role && role !== 'new' ? role : null
  const readOnly = editing?.builtin ?? false
  const [name, setName] = useState(editing ? (readOnly ? `${editing.name} (custom)` : editing.name) : '')
  const [description, setDescription] = useState(editing?.description ?? '')
  const [perms, setPerms] = useState<Set<string>>(new Set(editing?.permissions ?? []))
  const save = useMutation({
    mutationFn: () => editing && !readOnly
      ? call(api.PATCH('/api/v1/roles/{role_id}', { params: { path: { role_id: editing.id } }, body: { name, description, permissions: [...perms] } }))
      : call(api.POST('/api/v1/roles', { body: { name, description, permissions: [...perms], based_on: editing?.key ?? null } })),
    onSuccess: () => { invalidatePeople(queryClient); onClose() },
  })
  const remove = useMutation({
    mutationFn: () => call(api.DELETE('/api/v1/roles/{role_id}', { params: { path: { role_id: (editing as Role).id } } })),
    onSuccess: () => { invalidatePeople(queryClient); onClose() },
  })
  const err = (save.error ?? remove.error) instanceof ApiError ? (save.error ?? remove.error) as ApiError : null
  const areas = new Map<string, Schemas['PermissionOut'][]>()
  for (const p of catalog.data ?? []) areas.set(p.area, [...(areas.get(p.area) ?? []), p])
  const startFrom = (key: string) => {
    const base = roles.data?.find((r) => r.key === key)
    if (base) setPerms(new Set(base.permissions))
  }
  const title = editing ? (readOnly ? `Copy ${editing.name}` : `Edit ${editing.name}`) : 'Create a role'
  return (
    <Dialog title={title} isOpen={role !== null} onOpenChange={(o) => { if (!o) onClose() }}>
      <Form className={a.form} onSubmit={(e) => { e.preventDefault(); save.mutate() }} validationErrors={err?.fieldErrors}>
        {readOnly && <InlineAlert>Built-in roles can't change. Saving creates a new role you can edit.</InlineAlert>}
        {err && Object.keys(err.fieldErrors).length === 0 && <InlineAlert tone="error">{err.message}</InlineAlert>}
        <TextField label="Name" name="name" value={name} onChange={setName} isRequired maxLength={60} autoFocus />
        <TextField label="What it's for" value={description} onChange={setDescription} optional maxLength={300} />
        {!editing && (
          <SelectField label="Start from" value="" placeholder="Choose a built-in role (optional)" onChange={startFrom}
            options={(roles.data ?? []).filter((r) => r.builtin && r.key !== 'owner').map((r) => ({ value: r.key, label: r.name }))} />
        )}
        <div className={a.checks}>
          {[...areas.entries()].map(([area, items]) => (
            <fieldset key={area} className={a.checkGroup}>
              <legend>{area}</legend>
              {items.map((p) => (
                <label key={p.key} className={a.check}>
                  <input type="checkbox" checked={perms.has(p.key)} onChange={(e) => setPerms((s) => {
                    const n = new Set(s)
                    if (e.target.checked) n.add(p.key); else n.delete(p.key)
                    return n
                  })} />
                  <span>{p.description}{p.company_wide && <span className={a.sub}>Only when the role is held for the whole company</span>}</span>
                </label>
              ))}
            </fieldset>
          ))}
        </div>
        <div className={a.actions}>
          <Button type="submit" variant="primary" isPending={save.isPending}>{editing && !readOnly ? 'Save' : 'Create role'}</Button>
          <Button variant="quiet" onPress={onClose}>Cancel</Button>
          {editing && !readOnly && <Button variant="danger" isDisabled={editing.assigned > 0} isPending={remove.isPending} onPress={() => remove.mutate()}>Delete</Button>}
        </div>
      </Form>
    </Dialog>
  )
}

export function RolesTab() {
  const session = useSession()
  const roles = useQuery(rolesQuery)
  const catalog = useQuery(permissionsQuery)
  const [open, setOpen] = useState<Role | 'new' | null>(null)
  const manage = can(session, 'roles.manage')
  const describe = new Map((catalog.data ?? []).map((p) => [p.key, p.description]))
  return (
    <Section id="roles" title="Roles" meta={roles.data ? String(roles.data.length) : undefined}>
      <p className={a.muted} style={{ paddingTop: 'var(--space-5)' }}>
        A role is a set of permissions. Giving someone a role in a department lets them use those permissions there and in every department inside it.
      </p>
      {manage && <div className={a.toolbar}><span /><Button variant="primary" onPress={() => setOpen('new')}>Create a role</Button></div>}
      {!roles.data ? <Skeleton height={200} /> : (
        <table className={a.table}>
          <thead><tr><th scope="col">Role</th><th scope="col">Can</th><th scope="col">People</th>{manage && <th scope="col"><span className="visually-hidden">Actions</span></th>}</tr></thead>
          <tbody>
            {roles.data.map((r) => (
              <tr key={r.id}>
                <td><span className={a.strong}>{r.name}</span><span className={a.sub}>{r.builtin ? 'Built in' : 'Custom'}{r.description ? ` · ${r.description}` : ''}</span></td>
                <td>{r.permissions.length === catalog.data?.length ? 'Everything' : r.permissions.map((p) => describe.get(p) ?? p).join('; ')}</td>
                <td className="num">{r.assigned}</td>
                {manage && <td><Button size="s" variant="quiet" isDisabled={r.key === 'owner'} onPress={() => setOpen(r)}>{r.builtin ? 'Copy' : 'Edit'}<span className="visually-hidden"> {r.name}</span></Button></td>}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {open !== null && <RoleDialog key={open === 'new' ? 'new' : open.id} role={open} onClose={() => setOpen(null)} />}
    </Section>
  )
}

export function People() {
  const members = useQuery(membersQuery)
  const units = useQuery(departmentsAdminQuery)
  return (
    <>
      <FieldHeader title="People" description="Who is in the company, which departments they belong to, and what each role lets them do." />
      <PageBody>
        <TabNav label="People" items={[
          { to: '/people', label: 'Members', meta: members.data?.length },
          { to: '/people/departments', label: 'Departments', meta: units.data?.length },
          { to: '/people/roles', label: 'Roles' },
        ]} />
        <Outlet />
      </PageBody>
    </>
  )
}
