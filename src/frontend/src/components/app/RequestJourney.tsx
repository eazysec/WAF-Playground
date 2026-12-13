import { useMemo, useCallback } from 'react'
import {
  ReactFlow,
  ReactFlowProvider,
  BaseEdge,
  EdgeLabelRenderer,
  Handle,
  Position,
  useReactFlow,
  type NodeTypes,
  type EdgeTypes,
  type Node,
  type Edge,
  type EdgeProps,
  type NodeProps,
} from '@xyflow/react'
import '@xyflow/react/dist/base.css'
import {
  type JourneyData,
  type RequestState,
  STATE_COLORS,
  STATE_LABELS,
} from '@/lib/journey'

// ─── prefers-reduced-motion ───────────────────────────────────────────────────

function noAnim(): boolean {
  return typeof window !== 'undefined' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

// ─── Icônes SVG inline ────────────────────────────────────────────────────────

function IconMonitor() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="2" y="3" width="20" height="14" rx="2"/>
      <line x1="8" y1="21" x2="16" y2="21"/>
      <line x1="12" y1="17" x2="12" y2="21"/>
    </svg>
  )
}

function IconShield({ blocked }: { blocked?: boolean }) {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
      {blocked && <path d="M9 9l6 6M15 9l-6 6" strokeWidth="2.5"/>}
    </svg>
  )
}

function IconServer({ dimmed }: { dimmed?: boolean }) {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
      opacity={dimmed ? 0.45 : 1}>
      <rect x="2" y="2" width="20" height="8" rx="2"/>
      <rect x="2" y="14" width="20" height="8" rx="2"/>
      <circle cx="6" cy="6" r="1" fill="currentColor"/>
      <circle cx="6" cy="18" r="1" fill="currentColor"/>
    </svg>
  )
}

// ─── Arête arc de retour (réponse WAF → Runner ou Cible → Runner) ─────────────
// Dessine un chemin en L : source-bottom → bas → gauche → target-bottom

type ReturnArcData = { label?: string; color: string; animated?: boolean }

function ReturnArcEdge({
  sourceX, sourceY, targetX, targetY,
  data, markerEnd, style,
}: EdgeProps) {
  const d = data as ReturnArcData | undefined
  const arcDown = 46   // profondeur de l'arc sous les nœuds
  const midY   = Math.max(sourceY, targetY) + arcDown

  // Chemin en L : source → bas → gauche → target
  const edgePath = `M ${sourceX} ${sourceY} V ${midY} H ${targetX} V ${targetY}`

  // Position du label : centre horizontal de l'arc, bas du chemin
  const labelX = (sourceX + targetX) / 2
  const labelY = midY + 10

  const arcColor = d?.color ?? '#94a3b8'
  const isAnimated = !noAnim() && (d?.animated ?? false)

  return (
    <>
      <BaseEdge
        path={edgePath}
        markerEnd={markerEnd}
        style={{
          stroke: arcColor,
          strokeWidth: 2,
          fill: 'none',
          ...(style ?? {}),
        }}
      />
      {/* Animation de flux sur l'arc (désactivée si prefers-reduced-motion) */}
      {isAnimated && (
        <path
          d={edgePath}
          fill="none"
          stroke={arcColor}
          strokeWidth={2}
          strokeDasharray="8 16"
          strokeLinecap="round"
          style={{
            animation: 'react-flow__dashdraw 1s linear infinite reverse',
            opacity: 0.7,
          }}
        />
      )}
      {d?.label && (
        <EdgeLabelRenderer>
          <div
            style={{
              position: 'absolute',
              transform: `translate(-50%, 0%) translate(${labelX}px, ${labelY}px)`,
              pointerEvents: 'none',
              fontSize: 10,
              fontWeight: 700,
              color: arcColor,
              background: '#0f1117',
              padding: '1px 5px',
              borderRadius: 3,
              border: `1px solid ${arcColor}40`,
              whiteSpace: 'nowrap',
            }}
          >
            {d.label}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}

// ─── Nœud générique ──────────────────────────────────────────────────────────

type JourneyNodeData = Record<string, unknown> & {
  kind: 'runner' | 'waf' | 'target'
  title: string
  sub: string
  state: RequestState | 'neutral'
  selected: boolean
  dimmed: boolean
}

function JourneyNode({ data }: NodeProps) {
  const d = data as JourneyNodeData
  const color = d.state === 'neutral' ? '#94a3b8' : STATE_COLORS[d.state]
  const icon =
    d.kind === 'runner' ? <IconMonitor /> :
    d.kind === 'waf'    ? <IconShield blocked={d.state === 'blocked'} /> :
    <IconServer dimmed={d.dimmed} />

  return (
    <div
      role="button"
      tabIndex={0}
      aria-label={`${d.title}${d.state !== 'neutral' ? ` — ${STATE_LABELS[d.state as RequestState]}` : ''}`}
      aria-pressed={d.selected}
      onKeyDown={event => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          event.stopPropagation()
          event.currentTarget.click()
        }
      }}
      style={{
        background: '#1a1f2e',
        border: d.selected ? `2px solid ${color}` : `1px solid ${color}50`,
        borderRadius: 8,
        padding: '10px 16px',
        minWidth: 160,
        cursor: 'pointer',
        userSelect: 'none',
        opacity: d.dimmed ? 0.38 : 1,
        boxShadow: d.selected ? `0 0 0 3px ${color}1a` : undefined,
      }}
    >
      <Handle id="left"   type="target" position={Position.Left}   style={{ opacity: 0, pointerEvents: 'none' }} />
      <Handle id="right"  type="source" position={Position.Right}  style={{ opacity: 0, pointerEvents: 'none' }} />
      <Handle id="bottom" type="source" position={Position.Bottom} style={{ opacity: 0, pointerEvents: 'none' }} />
      <Handle id="bottom-t" type="target" position={Position.Bottom} style={{ opacity: 0, pointerEvents: 'none' }} />

      <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 5, color }}>
        {icon}
        <span style={{ fontWeight: 700, fontSize: 12, color: '#e2e8f0' }}>{d.title}</span>
      </div>
      <div style={{ color: '#8b98a9', fontSize: 10, lineHeight: 1.4 }}>{d.sub}</div>
    </div>
  )
}

// ─── Bouton recentrer ─────────────────────────────────────────────────────────

function FitBtn() {
  const { fitView } = useReactFlow()
  return (
    <button
      onClick={() => fitView({ padding: 0.25, duration: 250 })}
      aria-label="Recentrer"
      title="Recentrer"
      style={{
        position: 'absolute', bottom: 8, right: 8, zIndex: 10,
        background: '#1a1f2e', border: '1px solid #2d3748', borderRadius: 5,
        color: '#8b98a9', fontSize: 10, padding: '4px 8px', cursor: 'pointer',
      }}
    >
      ⊕
    </button>
  )
}

const NODE_TYPES: NodeTypes = { journey: JourneyNode }
const EDGE_TYPES: EdgeTypes = { returnArc: ReturnArcEdge }

// ─── Composant principal ──────────────────────────────────────────────────────

export type { RequestState }

export interface RequestJourneyProps {
  data: JourneyData
  selectedNode?: 'runner' | 'waf' | 'target' | null
  onSelectNode?: (node: 'runner' | 'waf' | 'target' | null) => void
}

function RequestJourneyInner({ data, selectedNode, onSelectNode }: RequestJourneyProps) {
  const { waf, target, request } = data
  const state = waf.decision
  const color = STATE_COLORS[state]
  const anim = !noAnim()

  // ── Nœuds : layout horizontal ─────────────────────────────────────────────
  const nodes: Node[] = useMemo(() => [
    {
      id: 'runner',
      type: 'journey',
      position: { x: 0, y: 0 },
      data: {
        kind: 'runner', title: 'Runner',
        sub: `${request.method} ${request.originalPath ?? request.uri}`,
        state: 'neutral' as const,
        selected: selectedNode === 'runner',
        dimmed: false,
      } satisfies JourneyNodeData,
    },
    {
      id: 'waf',
      type: 'journey',
      position: { x: 240, y: 0 },
      data: {
        kind: 'waf', title: waf.engine,
        sub: waf.version ? `v${waf.version}` : 'Version inconnue',
        state,
        selected: selectedNode === 'waf',
        dimmed: false,
      } satisfies JourneyNodeData,
    },
    {
      id: 'target',
      type: 'journey',
      position: { x: 480, y: 0 },
      data: {
        kind: 'target', title: 'Cible',
        sub: target.url,
        state: target.reached === false ? 'blocked' as const :
               target.reached === true ? 'allowed' as const : 'unknown' as const,
        selected: selectedNode === 'target',
        dimmed: target.reached === false,
      } satisfies JourneyNodeData,
    },
  ], [request, waf, target, state, selectedNode])

  // ── Arêtes : topologie selon l'état ───────────────────────────────────────
  const edges: Edge[] = useMemo(() => {
    const list: Edge[] = []

    // 1. Runner → WAF (requête, toujours)
    list.push({
      id: 'e-req',
      source: 'runner', sourceHandle: 'right',
      target: 'waf',    targetHandle: 'left',
      label: 'Requête',
      labelStyle: { fill: '#8b98a9', fontSize: 9 },
      labelBgStyle: { fill: '#0f1117', fillOpacity: 0.9 },
      animated: anim && state !== 'unknown',
      style: { stroke: state === 'unknown' ? '#6b7280' : color, strokeWidth: 2,
        ...(state === 'unknown' ? { strokeDasharray: '6 4' } : {}) },
    })

    const received = target.reached === true
    const interrupted = state === 'blocked' && target.reached === false
    const forwardColor = interrupted ? '#ef4444' : received ? color : '#8297b2'
    list.push({
      id: 'e-waf-target',
      source: 'waf', sourceHandle: 'right',
      target: 'target', targetHandle: 'left',
      label: interrupted ? '✕' : received ? '✓' : '?',
      labelStyle: { fill: forwardColor, fontSize: 13, fontWeight: 700 },
      labelBgStyle: { fill: '#0f1117', fillOpacity: 0.9 },
      animated: anim && received && target.reachedConfidence === 'confirmed',
      style: { stroke: forwardColor, strokeWidth: 2, ...(!received ? { strokeDasharray: '5 4' } : {}) },
    })

    const { source, sourceConfidence, statusCode } = data.response
    if (source !== 'unknown' && sourceConfidence !== 'unknown' && statusCode != null) {
      list.push({
        id: 'e-return',
        type: 'returnArc',
        source, sourceHandle: 'bottom',
        target: 'runner', targetHandle: 'bottom-t',
        data: {
          label: `← HTTP ${statusCode} (${source === 'waf' ? 'WAF' : 'Cible'})`,
          color: source === 'waf' ? '#ef4444' : '#81d9aa',
          animated: anim && sourceConfidence === 'confirmed',
        } satisfies ReturnArcData,
      })
    }

    return list
  }, [state, color, anim, data.response, target])

  const handleNodeClick = useCallback((_: React.MouseEvent, node: Node) => {
    const kind = (node.data as JourneyNodeData).kind
    onSelectNode?.(selectedNode === kind ? null : kind)
  }, [onSelectNode, selectedNode])

  return (
    <div style={{
      background: '#0f1117', borderRadius: 10, border: '1px solid #2d3748',
      height: '100%', position: 'relative',
    }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        edgeTypes={EDGE_TYPES}
        fitView
        fitViewOptions={{ padding: 0.35 }}
        panOnDrag
        zoomOnScroll
        zoomOnPinch
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        proOptions={{ hideAttribution: true }}
        style={{ background: '#0f1117', borderRadius: 10 }}
        onNodeClick={handleNodeClick}
        minZoom={0.3}
        maxZoom={2}
      >
        <FitBtn />
      </ReactFlow>

      {/* Légende flottante */}
      <div style={{
        position: 'absolute', bottom: 8, left: 10,
        display: 'flex', gap: 12, flexWrap: 'wrap',
        fontSize: 10, pointerEvents: 'none',
      }}>
        {(Object.entries(STATE_LABELS) as [RequestState, string][]).map(([s, label]) => (
          <span key={s} style={{ display: 'flex', alignItems: 'center', gap: 4, color: STATE_COLORS[s] }}>
            <span aria-hidden="true" style={{
              display: 'inline-block', width: 14, height: 2,
              background: s === 'unknown' ? 'none' : STATE_COLORS[s],
              borderRadius: 1,
              ...(s === 'unknown' ? { borderTop: `2px dashed ${STATE_COLORS[s]}`, opacity: 0.7 } : {}),
            }} />
            {label}
          </span>
        ))}
      </div>
    </div>
  )
}

export function RequestJourney(props: RequestJourneyProps) {
  return (
    <ReactFlowProvider>
      <RequestJourneyInner {...props} />
    </ReactFlowProvider>
  )
}
