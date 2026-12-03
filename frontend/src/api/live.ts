// One EventSource per signed-in tab (system design §8). Events only say what changed; the hook marks the
// matching queries stale and React Query refetches what is on screen. Bursts are coalesced per animation frame.
import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { useEffect, useState } from 'react'

import { EVENT_KEYS } from './queries'

export type LiveState = 'connecting' | 'live' | 'reconnecting'

export function useLiveUpdates(): LiveState {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [state, setState] = useState<LiveState>('connecting')

  useEffect(() => {
    if (typeof EventSource === 'undefined') return
    const source = new EventSource('/api/v1/stream', { withCredentials: true })
    const pending = new Set<string>()
    let frame = 0
    const flush = () => {
      frame = 0
      const keys = new Map<string, readonly string[]>()
      for (const type of pending) for (const key of EVENT_KEYS[type] ?? []) keys.set(key.join('/'), key)
      pending.clear()
      for (const key of keys.values()) void queryClient.invalidateQueries({ queryKey: key })
    }
    const onEvent = (e: MessageEvent) => {
      pending.add(e.type)
      if (!frame) frame = requestAnimationFrame(flush)
    }
    for (const type of Object.keys(EVENT_KEYS)) source.addEventListener(type, onEvent)
    source.addEventListener('session.ended', () => {
      source.close()
      queryClient.clear()
      void navigate({ to: '/', replace: true })
    })
    let wasDown = false
    source.onopen = () => {
      setState('live')
      // Anything could have changed while the connection was down.
      if (wasDown) void queryClient.invalidateQueries()
      wasDown = false
    }
    source.onerror = () => {
      wasDown = true
      setState('reconnecting')
    }
    return () => {
      if (frame) cancelAnimationFrame(frame)
      source.close()
    }
  }, [queryClient, navigate])

  return state
}
