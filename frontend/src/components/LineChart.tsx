import { useEffect, useRef, useState } from 'react'
import type { Baseline } from '../useKairo'
import { fmtValue } from '../format'
import { useTime } from '../workspace'

type Props = {
  values: (number | null)[]
  start: number // tick of values[0]
  unit: string
  name: string
  baseline?: Baseline
  tone?: 'normal' | 'ripple' | 'root'
  marker?: { tick: number; label: string } | null
  height?: number
}

const PAD = { top: 12, right: 12, bottom: 24, left: 52 }

/**
 * One metric over time against its normal range. A shaded band marks normal (±2 usual spreads), a
 * crosshair snaps to the nearest hour on hover or arrow keys, and an optional marker shows when a
 * problem opened. Single series, so no legend: the card title names it.
 */
export function LineChart({ values, start, unit, name, baseline, tone = 'normal', marker, height = 180 }: Props) {
  const wrap = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(560)
  const [hover, setHover] = useState<number | null>(null)
  const time = useTime()

  useEffect(() => {
    const el = wrap.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(240, Math.round(e.contentRect.width))))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const pts = values.map((v, i) => ({ i, v })).filter((p): p is { i: number; v: number } => p.v !== null)
  if (pts.length < 2) return <div ref={wrap} className="chart chart--empty" style={{ height }}>Not enough data yet</div>

  let lo = Math.min(...pts.map((p) => p.v))
  let hi = Math.max(...pts.map((p) => p.v))
  if (baseline) {
    lo = Math.min(lo, baseline.normal - 3 * baseline.spread)
    hi = Math.max(hi, baseline.normal + 3 * baseline.spread)
  }
  const ticks = niceTicks(lo, hi, 4)
  lo = ticks[0]
  hi = ticks[ticks.length - 1]
  const iw = width - PAD.left - PAD.right
  const ih = height - PAD.top - PAD.bottom
  const n = values.length
  const x = (i: number) => PAD.left + (n === 1 ? 0 : (i / (n - 1)) * iw)
  const y = (v: number) => PAD.top + ih - ((v - lo) / (hi - lo || 1)) * ih
  const d = pts.map((p, k) => `${k ? 'L' : 'M'}${x(p.i).toFixed(1)},${y(p.v).toFixed(1)}`).join('')

  // x ticks at the start of each day (or every quarter day on short ranges); weekly for daily data
  const P = time.perDay
  const coarse = P === 1 || n > 3 * P
  const every = P === 1 ? (n > 60 ? 7 : 1) : coarse ? P : Math.max(1, Math.round(P / 4))
  const xTicks: number[] = []
  for (let i = 0; i < n; i++) if ((start + i) % every === 0) xTicks.push(i)

  const at = hover !== null ? values[hover] : null
  const markerI = marker ? marker.tick - start : -1

  function pick(clientX: number) {
    const r = wrap.current!.getBoundingClientRect()
    const i = Math.round(((clientX - r.left - PAD.left) / iw) * (n - 1))
    setHover(Math.max(0, Math.min(n - 1, i)))
  }

  return (
    <div
      ref={wrap}
      className={`chart chart--${tone}`}
      tabIndex={0}
      role="img"
      aria-label={`${name} over the last ${time.duration(n)}`}
      onPointerMove={(e) => pick(e.clientX)}
      onPointerLeave={() => setHover(null)}
      onBlur={() => setHover(null)}
      onKeyDown={(e) => {
        if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
          e.preventDefault()
          setHover((h) => Math.max(0, Math.min(n - 1, (h ?? n - 1) + (e.key === 'ArrowLeft' ? -1 : 1))))
        }
      }}
    >
      <svg width={width} height={height}>
        {baseline && (
          <rect
            className="chart__band"
            x={PAD.left}
            width={iw}
            y={y(Math.min(hi, baseline.normal + 2 * baseline.spread))}
            height={Math.max(1, y(Math.max(lo, baseline.normal - 2 * baseline.spread)) - y(Math.min(hi, baseline.normal + 2 * baseline.spread)))}
          />
        )}
        {ticks.map((t) => (
          <g key={t}>
            <line className="chart__grid" x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} />
            <text className="chart__tick" x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">
              {fmtValue(t, unit)}
            </text>
          </g>
        ))}
        {xTicks.map((i) => (
          <text key={i} className="chart__tick" x={x(i)} y={height - 6} textAnchor="middle">
            {time.axis(start + i, coarse)}
          </text>
        ))}
        {markerI >= 0 && markerI < n && (
          <g className="chart__marker">
            <line x1={x(markerI)} x2={x(markerI)} y1={PAD.top} y2={PAD.top + ih} />
            <text x={x(markerI) + 4} y={PAD.top + 10}>{marker!.label}</text>
          </g>
        )}
        <path className="chart__line" d={d} fill="none" />
        {hover !== null && (
          <g className="chart__cross">
            <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + ih} />
            {at !== null && <circle cx={x(hover)} cy={y(at)} r={4} />}
          </g>
        )}
      </svg>
      {hover !== null && (
        <div className="chart__tip" style={{ left: Math.min(width - 150, Math.max(0, x(hover) + 10)), top: PAD.top }}>
          <strong>{at !== null ? `${fmtValue(at, unit)}${unit !== 'USD' ? ` ${unit}` : ''}` : 'No reading'}</strong>
          <span>{time.clock(start + hover)}</span>
          {baseline && at !== null && <span>{fmtDelta(at, baseline.normal)} vs normal</span>}
        </div>
      )}
    </div>
  )
}

function fmtDelta(v: number, normal: number): string {
  if (!normal) return '–'
  const p = (100 * (v - normal)) / Math.abs(normal)
  return `${p > 0 ? '+' : p < 0 ? '−' : ''}${Math.abs(p) >= 10 ? Math.round(Math.abs(p)) : Math.abs(p).toFixed(1)}%`
}

function niceTicks(lo: number, hi: number, count: number): number[] {
  const span = hi - lo || Math.abs(hi) || 1
  const raw = span / count
  const mag = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag
  const first = Math.floor(lo / step) * step
  const out: number[] = []
  for (let t = first; out.length < 12; t += step) {
    out.push(Number(t.toFixed(10)))
    if (t >= hi) break
  }
  return out.length >= 2 ? out : [first, first + step]
}
