import { memo, useCallback, useEffect, useMemo, useState } from 'react'
import {
  Handle,
  Position,
  ReactFlow,
  useNodesInitialized,
  type NodeChange,
  type NodeDimensionChange,
  useReactFlow,
  ReactFlowProvider,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react'
import type { Graph, GraphNode, OrgNode } from '../api'
import { NODE_H, NODE_W, layoutLanes } from '../layout'
import { fmtPct, fmtUnit, fmtValue, type Focus } from '../format'
import { firstName, hueFor } from '../people'
import type { Baseline } from '../useKairo'
import { Avatar } from './Avatar'
import { Sparkline } from './Sparkline'

type MetricState = 'normal' | 'root' | 'ripple' | 'context'
type MetricData = { node: GraphNode; value?: number; history: number[]; baseline?: Baseline; state: MetricState; delta?: number; selected: boolean }
type LaneData = { name: string; count: number; width: number; height: number; odd: boolean; hue: string; lead: string | null }
type HiddenData = { units: string[]; count: number; width: number }

const MetricNode = memo(function MetricNode({ data }: NodeProps<Node<MetricData>>) {
  const { node, value, history, baseline, state, delta, selected } = data
  return (
    <div className={`metric metric--${state}${selected ? ' metric--selected' : ''}`} style={{ width: NODE_W, height: NODE_H }}>
      <Handle type="target" position={Position.Left} className="handle" isConnectable={false} />
      <div className="metric__name">{node.name}</div>
      <div className="metric__row">
        <span className="metric__value">
          {fmtValue(value, node.unit)}
          {fmtUnit(node.unit) && <span className="metric__unit"> {fmtUnit(node.unit)}</span>}
        </span>
        <Sparkline values={history} baseline={baseline} className="metric__spark" />
      </div>
      {(delta !== undefined || state === 'root') && (
        <div className="metric__flag">
          {state === 'root' ? (delta !== undefined ? `Root cause ${fmtPct(delta)}` : 'Root cause') : fmtPct(delta!)}
        </div>
      )}
      <Handle type="source" position={Position.Right} className="handle" isConnectable={false} />
    </div>
  )
})

function LaneNode({ data }: NodeProps<Node<LaneData>>) {
  return (
    <div className={`lane${data.odd ? ' lane--odd' : ''}`} style={{ width: data.width, height: data.height }}>
      <div className="lane__label" style={{ left: BLEED + 24 }}>
        <span className="lane__swatch" style={{ background: data.hue }} aria-hidden />
        <span className="lane__name">{data.name}</span>
        {data.lead && (
          <span className="lane__lead">
            <Avatar name={data.lead} hue={data.hue} size={18} />
            {firstName(data.lead)}
          </span>
        )}
      </div>
    </div>
  )
}

function HiddenNode({ data }: NodeProps<Node<HiddenData>>) {
  return (
    <div className="lane lane--hidden" style={{ width: data.width }}>
      <div className="lane__label" style={{ left: BLEED + 24 }}>
        <span className="lane__name">Outside your scope</span>
        <span className="lane__count">
          {listJoin(data.units)} {data.units.length === 1 ? 'is' : 'are'} hidden
          {data.count > 0 && ` (${data.count} ${data.count === 1 ? 'metric' : 'metrics'})`}
        </span>
      </div>
    </div>
  )
}

function listJoin(xs: string[]): string {
  return xs.length <= 1 ? (xs[0] ?? '') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`
}

// Lane bands run far past the graph on both sides so they always reach the canvas edges.
const BLEED = 3000

const nodeTypes = { metric: MetricNode, lane: LaneNode, hidden: HiddenNode }

type Props = {
  graph: Graph
  org: OrgNode[]
  values: Record<string, number>
  history: Record<string, number[]>
  baseline: Record<string, Baseline>
  focus: Focus
  selected: string | null
  onSelect: (id: string | null) => void
}

function Inner({ graph, org, values, history, baseline, focus, selected, onSelect }: Props) {
  const layout = useMemo(() => layoutLanes(graph, org), [graph, org])
  const { fitView } = useReactFlow()
  const measured = useNodesInitialized()
  // Nodes are rebuilt every tick (live values). React Flow keeps handle positions only for nodes that
  // carry their `measured` size, so record the sizes it reports and hand them back on every rebuild.
  const [dims, setDims] = useState<Record<string, { width: number; height: number }>>({})
  const onNodesChange = useCallback((changes: NodeChange[]) => {
    const sized = changes.filter((c): c is NodeDimensionChange => c.type === 'dimensions' && !!c.dimensions)
    if (sized.length) setDims((d) => ({ ...d, ...Object.fromEntries(sized.map((c) => [c.id, c.dimensions!])) }))
  }, [])
  const hasFocus = focus.path.size > 0 || Object.keys(focus.affected).length > 0

  // Refit when the structure changes (new viewer, new layout) once nodes have real sizes, and on resize.
  useEffect(() => {
    if (!measured) return
    const fit = () => fitView({ padding: 0.1, nodes: graph.nodes.map((n) => ({ id: n.id })) })
    fit()
    const onResize = fit
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [layout, measured, fitView, graph])

  const nodes = useMemo<Node[]>(() => {
    const out: Node[] = layout.lanes.map((l, i) => ({
      id: `lane:${l.id}`,
      type: 'lane',
      position: { x: -BLEED, y: l.y },
      data: {
        name: l.name,
        count: graph.nodes.filter((n) => n.org_node === l.id).length,
        width: layout.width + 2 * BLEED,
        height: l.height,
        odd: i % 2 === 1,
        hue: hueFor(l.id, org),
        lead: org.find((o) => o.id === l.id)?.lead?.name ?? null,
      },
      draggable: false,
      selectable: false,
      zIndex: -1,
    }))
    if (layout.hiddenUnits.length) {
      out.push({
        id: 'lane:hidden',
        type: 'hidden',
        position: { x: -BLEED, y: layout.height },
        data: { units: layout.hiddenUnits, count: graph.hidden_nodes, width: layout.width + 2 * BLEED },
        draggable: false,
        selectable: false,
        zIndex: -1,
      })
    }
    for (const n of graph.nodes) {
      const delta = focus.affected[n.id]
      const state: MetricState =
        n.id === focus.rootId ? 'root' : delta !== undefined ? 'ripple' : hasFocus ? 'context' : 'normal'
      out.push({
        id: n.id,
        type: 'metric',
        position: layout.pos[n.id],
        data: { node: n, value: values[n.id], history: history[n.id] ?? [], baseline: baseline[n.id], state, delta, selected: selected === n.id },
        draggable: false,
      })
    }
    return out.map((n) => (dims[n.id] ? { ...n, measured: dims[n.id] } : n))
  }, [layout, graph, org, values, history, baseline, focus, hasFocus, selected, dims])

  const edges = useMemo<Edge[]>(
    () =>
      graph.edges.map((e) => {
        const key = `${e.from}->${e.to}`
        const onPath = focus.pathEdges.has(key)
        const proposed = e.status === 'proposed'
        return {
          id: key,
          source: e.from,
          target: e.to,
          // suggested links are drawn dashed: visible, but not used for tracing until confirmed
          className: onPath ? 'edge edge--path' : proposed ? 'edge edge--proposed' : hasFocus ? 'edge edge--context' : 'edge',
          selectable: false,
        }
      }),
    [graph, focus, hasFocus],
  )

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      onNodesChange={onNodesChange}
      nodeTypes={nodeTypes}
      nodesConnectable={false}
      nodesDraggable={false}
      zoomOnDoubleClick={false}
      minZoom={0.2}
      maxZoom={1.6}
      proOptions={{ hideAttribution: true }}
      onNodeClick={(_, n) => n.type === 'metric' && onSelect(n.id === selected ? null : n.id)}
      onPaneClick={() => onSelect(null)}
      fitView
      fitViewOptions={{ padding: 0.06 }}
    />
  )
}

export function LaneGraph(props: Props) {
  return (
    <ReactFlowProvider>
      <Inner {...props} />
    </ReactFlowProvider>
  )
}
