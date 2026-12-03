// Number and time formatting shared by every screen. Figures use tabular numerals via the .num class.

const compact = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1, notation: 'compact' })

export function formatValue(value: number | null | undefined, unit = ''): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '–'
  if (/^[A-Z]{3}$/.test(unit)) {
    try { return formatMoney(value, unit) } catch { /* not an ISO currency: fall through */ }
  }
  const abs = Math.abs(value)
  let text: string
  if (unit === '%') text = value.toFixed(abs < 10 ? 1 : 0)
  else if (abs >= 10_000) text = compact.format(value)
  else if (abs >= 100) text = Math.round(value).toLocaleString()
  else if (abs >= 10) text = value.toFixed(1)
  else text = value.toFixed(2).replace(/\.?0+$/, '') || '0'
  if (!unit) return text
  if (unit === '%') return `${text}%`
  if (/^[$€£₹¥]$/.test(unit)) return value < 0 ? `−${unit}${text.replace('-', '')}` : `${unit}${text}`
  return `${text} ${unit}`
}

export function formatChange(pct: number | null | undefined): string {
  if (pct === null || pct === undefined || Number.isNaN(pct)) return ''
  const rounded = Math.abs(pct) < 10 ? pct.toFixed(1) : pct.toFixed(0)
  return pct > 0 ? `+${rounded}%` : pct < 0 ? `−${rounded.replace('-', '')}%` : '0%'
}

export function formatMoney(value: number, currency: string): string {
  return new Intl.NumberFormat(undefined, { style: 'currency', currency, notation: Math.abs(value) >= 10_000 ? 'compact' : 'standard',
    maximumFractionDigits: Math.abs(value) >= 100 ? 0 : 2 }).format(value)
}

const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' })

/** "3 hours ago", relative to `now` (data time in a sandbox, wall time otherwise). */
export function ago(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return ''
  const seconds = (new Date(iso).getTime() - now.getTime()) / 1000
  const abs = Math.abs(seconds)
  if (abs < 60) return 'just now'
  if (abs < 3600) return rtf.format(Math.round(seconds / 60), 'minute')
  if (abs < 86400) return rtf.format(Math.round(seconds / 3600), 'hour')
  return rtf.format(Math.round(seconds / 86400), 'day')
}

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return ''
  return new Date(iso).toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit',
    minute: '2-digit' })
}

export function shortTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { weekday: 'short', hour: '2-digit', minute: '2-digit' })
}

export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n.toLocaleString()} ${n === 1 ? one : many}`
}
