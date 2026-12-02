import { memo } from 'react'

type Props = { values: number[]; width?: number; height?: number; className?: string }

/** Minimal line; scaled to its own range so shape (not magnitude) is what reads. */
export const Sparkline = memo(function Sparkline({ values, width = 72, height = 24, className }: Props) {
  if (values.length < 2) return <svg width={width} height={height} className={className} aria-hidden />
  let lo = Infinity
  let hi = -Infinity
  for (const v of values) {
    if (v < lo) lo = v
    if (v > hi) hi = v
  }
  const span = hi - lo || 1
  const step = width / (values.length - 1)
  const d = values
    .map((v, i) => `${i ? 'L' : 'M'}${(i * step).toFixed(1)},${(height - 2 - ((v - lo) / span) * (height - 4)).toFixed(1)}`)
    .join('')
  return (
    <svg width={width} height={height} className={className} aria-hidden>
      <path d={d} fill="none" strokeWidth={1.4} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
})
