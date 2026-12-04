// Sandbox clock and fault controls, shared by the Sandbox screen and the bar every sandbox screen shows.
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { type Schemas, api, call } from '../../api/client'
import { type Sandbox as SandboxT, sandboxQuery } from '../../api/queries'

export const SPEED_LABEL: Record<string, string> = { '0.1': 'Slow', '1': 'Normal', '6': 'Fast' }

export function speedText(speed: number, step: number): string {
  const perSecond = speed * step
  const hours = perSecond / 3600
  return hours >= 1 ? `${+hours.toFixed(1)} h per second` : `${Math.round(perSecond / 60)} min per second`
}

export function useSandboxControls() {
  const queryClient = useQueryClient()
  const set = (data: SandboxT) => {
    queryClient.setQueryData(sandboxQuery.queryKey, data)
    void queryClient.invalidateQueries({ queryKey: ['overview'] })
    void queryClient.invalidateQueries({ queryKey: ['problems'] })
    void queryClient.invalidateQueries({ queryKey: ['metrics'] })
    void queryClient.invalidateQueries({ queryKey: ['map'] })
  }
  const feed = useMutation({
    mutationFn: (body: Schemas['FeedPatch']) => call(api.PATCH('/api/v1/sandbox/feed', { body })),
    onSuccess: set,
  })
  const jump = useMutation({
    mutationFn: (hours: number) => call(api.POST('/api/v1/sandbox/feed/jump', { body: { hours } })),
    onSuccess: set,
  })
  const fault = useMutation({
    mutationFn: ({ key, stop }: { key: string; stop?: string }) => stop
      ? call(api.POST('/api/v1/sandbox/faults/{fault_id}/stop', { params: { path: { fault_id: stop } } }))
      : call(api.POST('/api/v1/sandbox/faults', { body: { fault: key } })),
    onSuccess: set,
  })
  const reset = useMutation({ mutationFn: () => call(api.POST('/api/v1/sandbox/reset')), onSuccess: set })
  return { feed, jump, fault, reset }
}
