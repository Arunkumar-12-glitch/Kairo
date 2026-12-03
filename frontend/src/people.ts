import type { OrgNode } from './api'

// Names arrive as "Priya (Procurement Mgr)": the person, then their title.
export function firstName(name: string): string {
  return name.replace(/\s*\(.*\)$/, '')
}

export function titleOf(name: string): string {
  const m = name.match(/\((.*)\)$/)
  return m ? m[1].replace(/\bMgr\b/, 'manager') : ''
}

export function initials(name: string): string {
  return firstName(name).slice(0, 1).toUpperCase()
}

// Department identity colours. They identify a department and nothing else, always next to its name,
// and stay clear of the three meaning colours (cause red, ripple amber, interactive navy).
// Validated with the dataviz palette checks: lightness band, chroma, CVD and normal-vision separation.
const HUES = ['#008a7a', '#7048c8', '#5c7e10', '#b8337f', '#4a5562']
export function hueFor(orgId: string, org: OrgNode[]): string {
  const units = org.filter((o) => o.parent !== null)
  const i = units.findIndex((o) => o.id === orgId)
  return i < 0 ? '#4a5562' : HUES[i % HUES.length]
}
