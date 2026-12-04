// A metric over time against its learned normal range, with a crosshair tooltip. One series, so no legend: the
// screen's title names it, and the band is labelled in the caption. A table view sits behind a toggle.
import { useId, useMemo, useRef, useState } from 'react'

import { formatValue, shortTime } from '../../lib/format'
import { Table } from '../../ui'
import styles from './SeriesChart.module.css'

export interface ChartPoint {
  ts: string
  value: number | null
  baseline: number | null
  low: number | null
  high: number | null
}

interface Props {
  points: ChartPoint[]
  unit: string
  label: string
  /** Index from which values are marked as part of a problem. */
  highlightFrom?: number | null
  tone?: 'cause' | 'affected'
}

const H = 240
const PAD = { top: 12, right: 12, bottom: 28, left: 56 }

export function SeriesChart({ points, unit, label, highlightFrom, tone = 'affected' }: Props) {
  const [width, setWidth] = useState(720)
  const [hover, setHover] = useState<number | null>(null)
  const [table, setTable] = useState(false)
  const ro = useRef<ResizeObserver | null>(null)
  const tableId = useId()
  const frame = (el: HTMLDivElement | null) => {
    ro.current?.disconnect()
    if (!el) return
    ro.current = new ResizeObserver(([e]) => setWidth(Math.max(280, e.contentRect.width)))
    ro.current.observe(el)
  }

  const geo = useMemo(() => {
    const vals = points.flatMap((p) => [p.value, p.low, p.high]).filter((v): v is number => v !== null)
    let min = vals.length ? Math.min(...vals) : 0
    let max = vals.length ? Math.max(...vals) : 1
    if (max - min < 1e-9) { min -= 1; max += 1 }
    const span = max - min
    min -= span * 0.06
    max += span * 0.06
    const iw = width - PAD.left - PAD.right
    const ih = H - PAD.top - PAD.bottom
    const x = (i: number) => PAD.left + (points.length <= 1 ? 0 : (i / (points.length - 1)) * iw)
    const y = (v: number) => PAD.top + ih - ((v - min) / (max - min)) * ih
    const ticks = Array.from({ length: 4 }, (_, k) => min + ((max - min) * (k + 0.5)) / 4)
    return { x, y, ticks, iw, ih }
  }, [points, width])

  if (points.length < 2) return <p className={styles.empty}>Not enough readings to draw yet.</p>
  const { x, y, ticks } = geo
  const path = (from: number, to: number) => {
    let d = ''
    let pen = false
    for (let i = from; i <= to; i++) {
      const v = points[i].value
      if (v === null) { pen = false; continue }
      d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`
      pen = true
    }
    return d
  }
  const bandIdx = points.map((p, i) => (p.low !== null && p.high !== null ? i : -1)).filter((i) => i >= 0)
  const band = bandIdx.length > 1
    ? bandIdx.map((i, k) => `${k ? 'L' : 'M'}${x(i)},${y(points[i].high as number)}`).join('')
      + [...bandIdx].reverse().map((i) => `L${x(i)},${y(points[i].low as number)}`).join('') + 'Z'
    : ''
  const hl = highlightFrom !== null && highlightFrom !== undefined && highlightFrom >= 0 ? highlightFrom : null
  const dayTicks = points.map((p, i) => ({ i, d: new Date(p.ts) })).filter(({ i, d }) =>
    i > 0 && d.getHours() === 0 && d.getMinutes() === 0)
  const step = Math.max(1, Math.ceil(dayTicks.length / Math.max(1, Math.floor(width / 110))))
  const hp = hover !== null ? points[hover] : null

  const onMove = (e: React.PointerEvent<SVGRectElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    const rel = (e.clientX - r.left) / r.width
    setHover(Math.max(0, Math.min(points.length - 1, Math.round(rel * (points.length - 1)))))
  }

  return (
    <div className={styles.wrap}>
      <div ref={frame} className={styles.frame}>
        <svg width={width} height={H} role="img" aria-label={label} className={`${styles.svg} ${styles[tone]}`}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} className={styles.grid} />
              <text x={PAD.left - 8} y={y(t)} className={styles.yLabel} dominantBaseline="middle" textAnchor="end">
                {formatValue(t, unit)}
              </text>
            </g>
          ))}
          {dayTicks.filter((_, k) => k % step === 0).map(({ i, d }) => (
            <text key={i} x={x(i)} y={H - 8} className={styles.xLabel} textAnchor="middle">
              {d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric' })}
            </text>
          ))}
          {band && <path d={band} className={styles.band} />}
          {hl !== null && (
            <rect x={x(hl)} y={PAD.top} width={Math.max(0, x(points.length - 1) - x(hl))} height={geo.ih}
              className={styles.window} />
          )}
          <path d={path(0, hl ?? points.length - 1)} className={styles.line} />
          {hl !== null && <path d={path(Math.max(0, hl - 1), points.length - 1)} className={styles.off} />}
          {hp && (
            <g aria-hidden="true">
              <line x1={x(hover as number)} x2={x(hover as number)} y1={PAD.top} y2={PAD.top + geo.ih} className={styles.cross} />
              {hp.value !== null && <circle cx={x(hover as number)} cy={y(hp.value)} r={4} className={styles.hoverDot} />}
            </g>
          )}
          <rect x={PAD.left} y={PAD.top} width={geo.iw} height={geo.ih} fill="transparent"
            onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
        </svg>
        {hp && (
          <div className={styles.tip} style={{ left: Math.min(width - 180, Math.max(0, x(hover as number) + 12)) }}>
            <p className={styles.tipTime}>{shortTime(hp.ts)}</p>
            <p className={`num ${styles.tipValue}`}>{formatValue(hp.value, unit)}</p>
            {hp.low !== null && hp.high !== null && (
              <p className={styles.tipRange}>Normal {formatValue(hp.low, unit)} – {formatValue(hp.high, unit)}</p>
            )}
          </div>
        )}
      </div>
      <div className={styles.foot}>
        <span className={styles.key}><span className={styles.keyBand} aria-hidden="true" /> Normal range, learned from history</span>
        <button type="button" className={styles.toggle} aria-expanded={table} aria-controls={tableId}
          onClick={() => setTable((t) => !t)}>
          {table ? 'Hide table' : 'Show as table'}
        </button>
      </div>
      {table && (
        <div id={tableId} className={styles.tableWrap}>
          <Table>
            <caption className="visually-hidden">{label}</caption>
            <thead><tr><th scope="col">Time</th><th scope="col">Value</th><th scope="col">Normal range</th></tr></thead>
            <tbody>
              {[...points].reverse().slice(0, 96).map((p) => (
                <tr key={p.ts}>
                  <td>{shortTime(p.ts)}</td>
                  <td className="num">{formatValue(p.value, unit)}</td>
                  <td className="num">{p.low !== null && p.high !== null ? `${formatValue(p.low, unit)} – ${formatValue(p.high, unit)}` : '–'}</td>
                </tr>
              ))}
            </tbody>
          </Table>
        </div>
      )}
    </div>
  )
}
