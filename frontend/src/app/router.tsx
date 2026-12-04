import type { QueryClient } from '@tanstack/react-query'
import {
  Outlet,
  createRootRouteWithContext,
  createRoute,
  createRouter,
  notFound,
  redirect,
} from '@tanstack/react-router'

import { sessionQuery } from '../api/session'
import { AcceptInvite } from '../features/auth/AcceptInvite'
import { CauseMap } from '../features/map/CauseMap'
import { Data, MetricsTab } from '../features/data/Data'
import { Member } from '../features/people/Member'
import { Metric } from '../features/data/Metric'
import { NotFound } from './NotFound'
import { Overview } from '../features/overview/Overview'
import { DepartmentsTab, MembersTab, People, RolesTab } from '../features/people/People'
import { Problem } from '../features/problems/Problem'
import { Problems } from '../features/problems/Problems'
import { ForgotPassword, ResetPassword } from '../features/auth/ResetPassword'
import { Sandbox } from '../features/sandbox/Sandbox'
import { SignIn } from '../features/auth/SignIn'
import { SignUp } from '../features/auth/SignUp'
import { applyTheme } from '../theme/colorMode'
import { AppShell } from './AppShell'
import { ErrorScreen } from './ErrorScreen'
import { PendingScreen } from './PendingScreen'

interface RouterContext {
  queryClient: QueryClient
}

/** Only same-site paths are accepted as a post-sign-in destination (no open redirect). */
const safeNext = (value: unknown) =>
  typeof value === 'string' && value.startsWith('/') && !value.startsWith('//') ? value : undefined

const rootRoute = createRootRouteWithContext<RouterContext>()({
  component: Outlet,
  notFoundComponent: NotFound,
  errorComponent: ErrorScreen,
})

const signInRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  validateSearch: (search: Record<string, unknown>): { next?: string } => ({ next: safeNext(search.next) }),
  beforeLoad: async ({ context }) => {
    const session = await context.queryClient.ensureQueryData(sessionQuery)
    if (session) throw redirect({ to: '/p/$slug', params: { slug: 'overview' } })
  },
  component: SignIn,
})

const signUpRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/signup',
  beforeLoad: async ({ context }) => {
    const session = await context.queryClient.ensureQueryData(sessionQuery)
    if (session) throw redirect({ to: '/p/$slug', params: { slug: 'overview' } })
  },
  component: SignUp,
})

const inviteRoute = createRoute({ getParentRoute: () => rootRoute, path: '/invite/$token', component: AcceptInvite })
const forgotRoute = createRoute({ getParentRoute: () => rootRoute, path: '/reset', component: ForgotPassword })
const resetRoute = createRoute({ getParentRoute: () => rootRoute, path: '/reset/$token', component: ResetPassword })

const appRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: 'app',
  beforeLoad: async ({ context, location }) => {
    const session = await context.queryClient.ensureQueryData(sessionQuery)
    if (!session) throw redirect({ to: '/', search: { next: location.href } })
    applyTheme(session.branding.seed_color)
  },
  component: AppShell,
  notFoundComponent: NotFound,
})

const pageRoute = createRoute({
  getParentRoute: () => appRoute,
  path: '/p/$slug',
  beforeLoad: ({ params }) => {
    // Custom pages arrive with the pages slice; until then Overview is the only page.
    if (params.slug !== 'overview') throw notFound()
  },
  component: Overview,
})

const problemsRoute = createRoute({
  getParentRoute: () => appRoute,
  path: '/problems',
  validateSearch: (search: Record<string, unknown>): { show?: 'mine' | 'resolved' } => ({
    show: search.show === 'mine' || search.show === 'resolved' ? search.show : undefined,
  }),
  component: Problems,
})

const problemRoute = createRoute({ getParentRoute: () => appRoute, path: '/problems/$id', component: Problem })
const mapRoute = createRoute({ getParentRoute: () => appRoute, path: '/map', component: CauseMap })
const dataRoute = createRoute({ getParentRoute: () => appRoute, path: '/data', component: Data })
const metricsTabRoute = createRoute({ getParentRoute: () => dataRoute, path: '/', component: MetricsTab })
const metricRoute = createRoute({ getParentRoute: () => appRoute, path: '/data/metrics/$id', component: Metric })
const peopleRoute = createRoute({ getParentRoute: () => appRoute, path: '/people', component: People })
const membersRoute = createRoute({ getParentRoute: () => peopleRoute, path: '/', component: MembersTab })
const departmentsRoute = createRoute({ getParentRoute: () => peopleRoute, path: '/departments', component: DepartmentsTab })
const rolesRoute = createRoute({ getParentRoute: () => peopleRoute, path: '/roles', component: RolesTab })
const memberRoute = createRoute({ getParentRoute: () => appRoute, path: '/people/$id', component: Member })
const sandboxRoute = createRoute({ getParentRoute: () => appRoute, path: '/sandbox', component: Sandbox })

const routeTree = rootRoute.addChildren([
  signInRoute,
  signUpRoute,
  inviteRoute,
  forgotRoute,
  resetRoute,
  appRoute.addChildren([
    pageRoute, problemsRoute, problemRoute, mapRoute, dataRoute.addChildren([metricsTabRoute]), metricRoute,
    sandboxRoute, peopleRoute.addChildren([membersRoute, departmentsRoute, rolesRoute]), memberRoute,
  ]),
])

export function makeRouter(queryClient: QueryClient) {
  return createRouter({ routeTree, context: { queryClient }, defaultPreload: 'intent', scrollRestoration: true,
    defaultPendingComponent: PendingScreen })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof makeRouter>
  }
}
