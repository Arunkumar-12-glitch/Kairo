import { type QueryClient, queryOptions, useQuery } from '@tanstack/react-query'

import { ApiError, type Schemas, api, call } from './client'

export type Session = Schemas['SessionOut']

/** The signed-in session, or null when signed out. Every authenticated screen reads it from the cache. */
export const sessionQuery = queryOptions({
  queryKey: ['session'],
  queryFn: async (): Promise<Session | null> => {
    try {
      return await call(api.GET('/api/v1/auth/session'))
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return null
      throw e
    }
  },
  staleTime: 60_000,
})

export function useSession(): Session {
  const { data } = useQuery(sessionQuery)
  if (!data) throw new Error('useSession is only available inside the signed-in app')
  return data
}

export function can(session: Session, permission: string): boolean {
  return session.permissions.includes(permission)
}

/** Re-reads the session now (after sign-in or sign-up). invalidateQueries would not refetch it, because no
 *  component observes the session on the public screens. */
export function refreshSession(queryClient: QueryClient): Promise<Session | null> {
  return queryClient.fetchQuery({ ...sessionQuery, staleTime: 0 })
}
