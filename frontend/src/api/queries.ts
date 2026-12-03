// Query definitions shared by screens, so live updates can invalidate them by key.
import { queryOptions } from '@tanstack/react-query'

import { type Schemas, api, call } from './client'

export type ProblemRow = Schemas['ProblemRowOut']
export type Problem = Schemas['ProblemOut']
export type Summary = Schemas['SummaryOut']
export type Department = Schemas['DepartmentOut']
export type MetricRow = Schemas['MetricOut']
export type Sandbox = Schemas['SandboxOut']
export type CauseMap = Schemas['MapOut']
export type Link = Schemas['LinkOut']

export type ProblemFilter = 'active' | 'mine' | 'resolved'

export const summaryQuery = queryOptions({
  queryKey: ['overview', 'summary'],
  queryFn: () => call(api.GET('/api/v1/overview/summary')),
})

export const departmentsQuery = queryOptions({
  queryKey: ['overview', 'departments'],
  queryFn: () => call(api.GET('/api/v1/overview/departments')),
})

export const problemsQuery = (filter: ProblemFilter) => queryOptions({
  queryKey: ['problems', 'list', filter],
  queryFn: () => call(api.GET('/api/v1/problems', {
    params: { query: filter === 'mine' ? { status: 'active', mine: true } : { status: filter } },
  })),
})

export const problemQuery = (id: string) => queryOptions({
  queryKey: ['problems', 'one', id],
  queryFn: () => call(api.GET('/api/v1/problems/{problem_id}', { params: { path: { problem_id: id } } })),
})

export const metricsQuery = queryOptions({
  queryKey: ['metrics', 'list'],
  queryFn: () => call(api.GET('/api/v1/metrics')),
})

export const metricQuery = (id: string) => queryOptions({
  queryKey: ['metrics', 'one', id],
  queryFn: () => call(api.GET('/api/v1/metrics/{metric_id}', { params: { path: { metric_id: id } } })),
})

export const seriesQuery = (id: string, steps: number) => queryOptions({
  queryKey: ['metrics', 'series', id, steps],
  queryFn: () => call(api.GET('/api/v1/metrics/{metric_id}/series', {
    params: { path: { metric_id: id }, query: { steps } },
  })),
})

export const linksQuery = queryOptions({
  queryKey: ['links'],
  queryFn: () => call(api.GET('/api/v1/links')),
})

export const mapQuery = queryOptions({
  queryKey: ['map'],
  queryFn: () => call(api.GET('/api/v1/map')),
})

export const sandboxQuery = queryOptions({
  queryKey: ['sandbox'],
  queryFn: () => call(api.GET('/api/v1/sandbox')),
})

/** Which cached queries each server event makes stale. */
export const EVENT_KEYS: Record<string, readonly (readonly string[])[]> = {
  'readings.written': [['overview'], ['metrics'], ['map'], ['sandbox']],
  'problem.opened': [['problems'], ['overview'], ['map'], ['sandbox'], ['metrics', 'list']],
  'problem.updated': [['problems'], ['overview'], ['map'], ['sandbox'], ['metrics', 'list']],
  'problem.resolved': [['problems'], ['overview'], ['map'], ['sandbox'], ['metrics', 'list']],
  'problem.escalated': [['problems'], ['overview']],
  'link.changed': [['links'], ['map']],
  'metric.changed': [['metrics'], ['overview'], ['map']],
  'feed.changed': [['sandbox'], ['overview', 'summary']],
  'member.changed': [['people'], ['org-units']],
  'page.published': [['pages']],
  'branding.changed': [['session']],
  'support.changed': [['support'], ['session']],
}

export type Member = Schemas['MemberOut']
export type MemberDetail = Schemas['MemberDetailOut']
export type DepartmentAdmin = Schemas['DepartmentAdminOut']
export type Role = Schemas['RoleOut']
export type PermissionInfo = Schemas['PermissionOut']

export const membersQuery = queryOptions({
  queryKey: ['people', 'members'],
  queryFn: () => call(api.GET('/api/v1/members')),
})

export const memberQuery = (id: string) => queryOptions({
  queryKey: ['people', 'member', id],
  queryFn: () => call(api.GET('/api/v1/members/{user_id}', { params: { path: { user_id: id } } })),
})

export const departmentsAdminQuery = queryOptions({
  queryKey: ['people', 'departments'],
  queryFn: () => call(api.GET('/api/v1/departments')),
})

export const rolesQuery = queryOptions({
  queryKey: ['people', 'roles'],
  queryFn: () => call(api.GET('/api/v1/roles')),
})

export const permissionsQuery = queryOptions({
  queryKey: ['people', 'permissions'],
  queryFn: () => call(api.GET('/api/v1/permissions')),
  staleTime: Infinity,
})
