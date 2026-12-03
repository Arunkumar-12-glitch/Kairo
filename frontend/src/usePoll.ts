import { useEffect, useState } from 'react'

/**
 * Load something now, again whenever `key` changes (for example when an incident opens), and every
 * `every` ms. The previous value stays on screen while a refresh is in flight.
 */
export function usePoll<T>(load: () => Promise<T>, key: unknown, every = 10_000): { data: T | null; error: string | null } {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    let alive = true
    const run = () =>
      load()
        .then((d) => alive && (setData(d), setError(null)))
        .catch((e) => alive && setError(String(e)))
    run()
    const t = window.setInterval(run, every)
    return () => {
      alive = false
      window.clearInterval(t)
    }
    // `load` is a fresh closure each render; `key` is what decides when to refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, every])
  return { data, error }
}
