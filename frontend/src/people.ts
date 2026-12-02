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

// Muted department colours. They identify a department and nothing else, so they stay clear of the
// three meaning colours: cause red, ripple amber and the interactive navy.
const HUES = ['#2f7a72', '#6a5aa8', '#6b7a2a', '#934c7c', '#7a6a58']

export function hueFor(orgId: string, org: OrgNode[]): string {
  const units = org.filter((o) => o.parent !== null)
  const i = units.findIndex((o) => o.id === orgId)
  return i < 0 ? '#4a5562' : HUES[i % HUES.length]
}
