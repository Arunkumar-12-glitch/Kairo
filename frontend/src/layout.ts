// Swimlane layout: one horizontal band per org unit, columns = causal rank (upstream left).
import type { Graph, OrgNode } from './api'

export const NODE_W = 176
export const NODE_H = 80
const LEFT = 24 // lane labels sit above the nodes, so the graph gets the full width
const LABEL_H = 34
const COL_W = 224
const ROW_H = 100
const PAD_Y = 16

export type Lane = { id: string; name: string; y: number; height: number }
export type Layout = {
  lanes: Lane[]
  pos: Record<string, { x: number; y: number }>
  width: number
  height: number
  hiddenUnits: string[]
}

function ranks(g: Graph): Record<string, number> {
  const parents: Record<string, string[]> = {}
  for (const n of g.nodes) parents[n.id] = []
  for (const e of g.edges) parents[e.to]?.push(e.from)
  const memo: Record<string, number> = {}
  const rank = (id: string, seen = new Set<string>()): number => {
    if (id in memo) return memo[id]
    if (seen.has(id)) return 0 // cycles are rejected by the backend; be safe anyway
    seen.add(id)
    const ps = parents[id] ?? []
    memo[id] = ps.length ? Math.max(...ps.map((p) => rank(p, seen) + 1)) : 0
    return memo[id]
  }
  for (const n of g.nodes) rank(n.id)
  return memo
}

export function layoutLanes(g: Graph, org: OrgNode[]): Layout {
  const r = ranks(g)
  const orgIndex = Object.fromEntries(org.map((o, i) => [o.id, i]))
  const byLane: Record<string, string[]> = {}
  for (const n of g.nodes) (byLane[n.org_node] ??= []).push(n.id)

  // Order lanes upstream-first by the mean rank of their connected metrics (isolated ones carry no flow).
  const connected = new Set(g.edges.flatMap((e) => [e.from, e.to]))
  const laneRank = (lid: string) => {
    const ids = byLane[lid].filter((id) => connected.has(id))
    const use = ids.length ? ids : byLane[lid]
    return use.reduce((s, id) => s + r[id], 0) / use.length
  }
  const laneIds = Object.keys(byLane).sort((a, b) => laneRank(a) - laneRank(b) || (orgIndex[a] ?? 0) - (orgIndex[b] ?? 0))

  const pos: Layout['pos'] = {}
  const lanes: Lane[] = []
  let y = 0
  let maxRank = 0
  for (const lid of laneIds) {
    const ids = [...byLane[lid]].sort((a, b) => r[a] - r[b])
    const rows: Set<number>[] = []
    const rowOf: Record<string, number> = {}
    for (const id of ids) {
      let row = rows.findIndex((taken) => !taken.has(r[id]))
      if (row < 0) row = rows.push(new Set()) - 1
      rows[row].add(r[id])
      rowOf[id] = row
      maxRank = Math.max(maxRank, r[id])
    }
    const height = LABEL_H + PAD_Y + NODE_H + (rows.length - 1) * ROW_H + PAD_Y
    for (const id of ids) pos[id] = { x: LEFT + r[id] * COL_W, y: y + LABEL_H + PAD_Y / 2 + rowOf[id] * ROW_H }
    lanes.push({ id: lid, name: org.find((o) => o.id === lid)?.name ?? lid, y, height })
    y += height
  }

  // Units with no visible metrics (and that aren't just containers of visible ones) are out of scope.
  const visibleUnits = new Set(laneIds)
  const ancestorsOfVisible = new Set<string>()
  for (const id of visibleUnits) {
    let p = org.find((o) => o.id === id)?.parent
    while (p) {
      ancestorsOfVisible.add(p)
      p = org.find((o) => o.id === p)?.parent ?? null
    }
  }
  const hiddenUnits = org
    .filter((o) => o.parent !== null && !visibleUnits.has(o.id) && !ancestorsOfVisible.has(o.id))
    .map((o) => o.name)

  return { lanes, pos, width: LEFT * 2 + maxRank * COL_W + NODE_W, height: y, hiddenUnits }
}
