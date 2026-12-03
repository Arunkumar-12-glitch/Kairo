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
import { NotFound } from '../screens/NotFound'
import { Overview } from '../screens/Overview'
import { SignIn } from '../screens/SignIn'
import { SignUp } from '../screens/SignUp'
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

const routeTree = rootRoute.addChildren([signInRoute, signUpRoute, appRoute.addChildren([pageRoute])])

export function makeRouter(queryClient: QueryClient) {
  return createRouter({ routeTree, context: { queryClient }, defaultPreload: 'intent', scrollRestoration: true,
    defaultPendingComponent: PendingScreen })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof makeRouter>
  }
}
