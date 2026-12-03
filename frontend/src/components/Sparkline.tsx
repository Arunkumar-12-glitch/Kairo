import { memo } from 'react'
import type { Baseline } from '../useKairo'

type Props = { values: number[]; baseline?: Baseline; width?: number; height?: number; className?: string }

/**
 * A quiet trend line. With a baseline it is drawn against the metric's normal range, smoothed over a
 * few hours, with the normal level as a faint dashed line. Everyday noise then reads as a flat line,
 * and only a real departure from normal makes the line move.
 */
export const Sparkline = memo(function Sparkline({ values, baseline, width = 72, height = 24, className }: Props) {
  if (values.length < 2) return <svg width={width} height={height} className={className} aria-hidden />
  const xs = baseline ? smooth(values, 4) : values
  let lo = Infinity
  let hi = -Infinity
  for (const v of xs) {
    if (v < lo) lo = v
    if (v > hi) hi = v
  }
  if (baseline) {
    const band = Math.max(6 * baseline.spread, Math.abs(baseline.normal) * 0.06)
    lo = Math.min(lo, baseline.normal - band)
    hi = Math.max(hi, baseline.normal + band)
  }
  const span = hi - lo || 1
  const step = width / (xs.length - 1)
  const y = (v: number) => (height - 2 - ((v - lo) / span) * (height - 4)).toFixed(1)
  const d = xs.map((v, i) => `${i ? 'L' : 'M'}${(i * step).toFixed(1)},${y(v)}`).join('')
  return (
    <svg width={width} height={height} className={className} aria-hidden>
      {baseline && <line x1={0} x2={width} y1={y(baseline.normal)} y2={y(baseline.normal)} className="spark__normal" />}
      <path d={d} fill="none" strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
})

function smooth(values: number[], w: number): number[] {
  return values.map((_, i) => {
    const from = Math.max(0, i - w + 1)
    let s = 0
    for (let j = from; j <= i; j++) s += values[j]
    return s / (i - from + 1)
  })
}
