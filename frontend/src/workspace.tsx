// The signed-in workspace: what company this is and how its clock works.
// Simulated companies run on business hours ("Day 15, 09:00"); uploaded data keeps its real timestamps.
import { createContext, useContext, useMemo } from 'react'
import type { WorkspaceInfo } from './api'

type Ctx = { info: WorkspaceInfo | null; refresh: () => void }
export const WorkspaceContext = createContext<Ctx>({ info: null, refresh: () => undefined })

export function useWorkspace(): Ctx {
  return useContext(WorkspaceContext)
}

export type TimeFmt = {
  /** The clock label for a tick: "Day 15, 09:00" or "Tue 8 Sep, 14:00". */
  clock: (tick: number) => string
  /** A span of ticks in words: "5 h", "2 d 3 h", "3 days". */
  duration: (ticks: number) => string
  /** Hour of day for a tick, or null when readings are daily or coarser. */
  hour: (tick: number) => number | null
  /** One reading in words, for captions: "hour", "day". */
  unit: string
  /** Readings per day, for chart ticks; 1 for daily or coarser data. */
  perDay: number
  /** Short axis label: the day when ``coarse``, else the time of day. */
  axis: (tick: number, coarse: boolean) => string
}

const HOUR = 3600
const DAY = 86400

function spanWords(seconds: number): string {
  if (seconds < HOUR) return seconds < 60 ? 'under a minute' : `${Math.round(seconds / 60)} min`
  if (seconds < DAY) return `${Math.round(seconds / HOUR)} h`
  const d = Math.floor(seconds / DAY)
  const h = Math.round((seconds % DAY) / HOUR)
  if (seconds >= 7 * DAY && h === 0) return d === 1 ? '1 day' : `${d} days`
  return h ? `${d} d ${h} h` : d === 1 ? '1 day' : `${d} days`
}

export function timeFmt(info: WorkspaceInfo | null): TimeFmt {
  const step = info?.step_seconds ?? HOUR
  const start = info?.start ? new Date(info.start) : null
  const perDay = Math.max(1, Math.round(DAY / step))
  if (!start) {
    // business time: tick 0 is Day 1, 00:00
    return {
      clock: (t) => {
        const day = Math.floor(t / perDay) + 1
        const hour = ((t % perDay) + perDay) % perDay
        return `Day ${day}, ${String(hour).padStart(2, '0')}:00`
      },
      duration: (n) => (n < 1 ? 'under an hour' : spanWords(n * step)),
      hour: (t) => ((t % perDay) + perDay) % perDay,
      unit: 'hour',
      perDay,
      axis: (t, coarse) =>
        coarse ? `Day ${Math.floor(t / perDay) + 1}` : `${String(((t % perDay) + perDay) % perDay).padStart(2, '0')}:00`,
    }
  }
  const dayFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' })
  const timeOfDay = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false })
  const at = (t: number) => new Date(start.getTime() + t * step * 1000)
  const sub = step < DAY
  const dateFmt = new Intl.DateTimeFormat('en-GB', sub
    ? { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }
    : { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
  return {
    clock: (t) => dateFmt.format(at(t)),
    duration: (n) => (n < 1 ? (sub ? 'under an hour' : 'under a day') : spanWords(n * step)),
    hour: (t) => (sub ? at(t).getHours() : null),
    unit: step < HOUR ? 'reading' : step < DAY ? 'hour' : step < 7 * DAY ? 'day' : step < 28 * DAY ? 'week' : 'month',
    perDay,
    axis: (t, coarse) => (coarse || !sub ? dayFmt.format(at(t)) : timeOfDay.format(at(t))),
  }
}

export function useTime(): TimeFmt {
  const { info } = useWorkspace()
  return useMemo(() => timeFmt(info), [info])
}
