// A live strip (design-system §7.4): one metric's recent values against its normal range. The line turns the
// status colour from the moment it left the range; values and change are printed beside it, so colour is
// never the only carrier.
import styles from './Strip.module.css'

interface Props {
  points: (number | null)[]
  low: (number | null)[]
  high: (number | null)[]
  onsetIndex?: number | null
  status: 'normal' | 'cause' | 'affected' | 'no_data'
  label: string
  height?: number
}

const W = 240

export function Strip({ points, low, high, onsetIndex, status, label, height = 44 }: Props) {
  const all = [...points, ...low, ...high].filter((v): v is number => v !== null && Number.isFinite(v))
  if (all.length < 2) return <div className={styles.empty} style={{ height }}>No data yet</div>
  let min = Math.min(...all)
  let max = Math.max(...all)
  if (max - min < 1e-9) { min -= 1; max += 1 }
  const pad = (max - min) * 0.08
  min -= pad
  max += pad
  const n = points.length
  const x = (i: number) => (n <= 1 ? 0 : (i / (n - 1)) * W)
  const y = (v: number) => height - ((v - min) / (max - min)) * height

  const line = (vals: (number | null)[], from = 0, to = vals.length - 1) => {
    let d = ''
    let pen = false
    for (let i = from; i <= to; i++) {
      const v = vals[i]
      if (v === null || !Number.isFinite(v)) { pen = false; continue }
      d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`
      pen = true
    }
    return d
  }

  let band = ''
  const idx = low.map((v, i) => (v !== null && high[i] !== null ? i : -1)).filter((i) => i >= 0)
  if (idx.length > 1) {
    band = idx.map((i, k) => `${k ? 'L' : 'M'}${x(i).toFixed(1)},${y(high[i] as number).toFixed(1)}`).join('')
    band += [...idx].reverse().map((i) => `L${x(i).toFixed(1)},${y(low[i] as number).toFixed(1)}`).join('') + 'Z'
  }
  const onset = status !== 'normal' && onsetIndex !== null && onsetIndex !== undefined ? onsetIndex : null
  const last = [...points].reverse().findIndex((v) => v !== null)
  const lastIdx = last < 0 ? -1 : n - 1 - last

  return (
    <svg viewBox={`0 0 ${W} ${height}`} preserveAspectRatio="none" className={`${styles.strip} ${styles[status]}`}
      role="img" aria-label={label} style={{ height }}>
      {band && <path d={band} className={styles.band} />}
      <path d={line(points, 0, onset ?? n - 1)} className={styles.line} vectorEffect="non-scaling-stroke" />
      {onset !== null && (
        <path d={line(points, Math.max(0, onset - 1), n - 1)} className={styles.off} vectorEffect="non-scaling-stroke" />
      )}
      {lastIdx >= 0 && (
        <circle cx={x(lastIdx)} cy={y(points[lastIdx] as number)} r={2.5} className={onset !== null ? styles.dotOff : styles.dot} />
      )}
    </svg>
  )
}
