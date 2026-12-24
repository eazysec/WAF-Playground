import { useMemo, useCallback } from 'react'
import {
  ReactFlow,
  ReactFlowProvider,
  BaseEdge,
  EdgeLabelRenderer,
  Handle,
  Position,
  MarkerType,
  useReactFlow,
  type NodeTypes,
  type EdgeTypes,
  type Node,
  type Edge,
  type EdgeProps,
  type NodeProps,
} from '@xyflow/react'
import '@xyflow/react/dist/base.css'
import './RequestJourney.css'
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
// Runner : fenêtre terminal avec prompt et curseur
function IconTerminal() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"
      stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      {/* Cadre fenêtre */}
      <rect x="2" y="3" width="20" height="17" rx="2.5"/>
      {/* Barre de titre */}
      <line x1="2" y1="8" x2="22" y2="8"/>
      {/* Dots titre */}
      <circle cx="5.5" cy="5.5" r="0.9" fill="currentColor" opacity="0.5"/>
      <circle cx="8.5" cy="5.5" r="0.9" fill="currentColor" opacity="0.5"/>
      {/* Prompt > */}
      <path d="M5.5 13.5l3 2-3 2"/>
      {/* Curseur */}
      <line x1="10.5" y1="17.5" x2="15.5" y2="17.5" strokeWidth="2"/>
    </svg>
  )
}

// WAF : bouclier avec lignes de règles (checkmark si passé, croix si bloqué)
function IconShieldWaf({ blocked }: { blocked?: boolean }) {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"
      stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      {/* Bouclier */}
      <path d="M12 2L4 5.5v5.5C4 16.5 8.5 21 12 22c3.5-1 8-5.5 8-11V5.5L12 2z"/>
      {/* Lignes de règles en fond */}
      <line x1="8.5" y1="11" x2="15.5" y2="11" strokeWidth="1" opacity="0.45"/>
      <line x1="8.5" y1="14" x2="15.5" y2="14" strokeWidth="1" opacity="0.45"/>
      {/* Décision : croix si bloqué, checkmark sinon */}
      {blocked ? (
        <path d="M9.5 9.5l5 5M14.5 9.5l-5 5" strokeWidth="2"/>
      ) : (
        <path d="M9 12.5l2.5 2.5 4-5" strokeWidth="2"/>
      )}
    </svg>
  )
}

// Cible : rack serveur avec 2 lames + voyant de connexion
function IconServerTarget({ dimmed }: { dimmed?: boolean }) {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"
      stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"
      opacity={dimmed ? 0.4 : 1}>
      {/* Chassis rack */}
      <rect x="2" y="4" width="17" height="6" rx="1.5"/>
      <rect x="2" y="13" width="17" height="6" rx="1.5"/>
      {/* Voyants statut */}
      <circle cx="16" cy="7" r="1.4" fill="currentColor"/>
      <circle cx="16" cy="16" r="1.4" fill="currentColor"/>
      {/* Connecteur réseau */}
      <line x1="21" y1="7" x2="23" y2="7"/>
      <line x1="21" y1="16" x2="23" y2="16"/>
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

  // Position du label : centre horizontal, au-dessus de la ligne de fond
  const labelX = (sourceX + targetX) / 2
  const labelY = midY - 14

  const arcColor = d?.color ?? '#94a3b8'
  const isAnimated = !noAnim() && (d?.animated ?? false)

  return (
    <>
      <BaseEdge
        path={edgePath}
        markerEnd={markerEnd}
        style={{
          stroke: arcColor,
          strokeWidth: 2.5,
          fill: 'none',
          filter: `drop-shadow(0 0 3px ${arcColor}60)`,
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
            className="rj-edge-label"
            style={{
              transform: `translate(-50%, 0%) translate(${labelX}px, ${labelY}px)`,
              color: arcColor,
              border: `1px solid ${arcColor}40`,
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
  // Runner : toujours bleu-cyan (neutre), WAF et Cible suivent l'état
  const iconColor = d.kind === 'runner' ? '#60a5fa' : color
  const icon =
    d.kind === 'runner' ? <span style={{ color: iconColor }}><IconTerminal /></span> :
    d.kind === 'waf'    ? <span style={{ color: iconColor }}><IconShieldWaf blocked={d.state === 'blocked'} /></span> :
    <span style={{ color: iconColor }}><IconServerTarget dimmed={d.dimmed} /></span>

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
      className="rj-node"
      style={{
        border: d.selected ? `2px solid ${color}` : `1px solid ${color}50`,
        opacity: d.dimmed ? 0.38 : 1,
        boxShadow: d.selected ? `0 0 0 3px ${color}1a` : undefined,
      }}
    >
      <Handle id="left"   type="target" position={Position.Left}   className="rj-handle" />
      <Handle id="right"  type="source" position={Position.Right}  className="rj-handle" />
      <Handle id="bottom" type="source" position={Position.Bottom} className="rj-handle" />
      <Handle id="bottom-t" type="target" position={Position.Bottom} className="rj-handle" />

      <div className="rj-node-header" style={{ color }}>
        {icon}
        <span className="rj-node-title">{d.title}</span>
      </div>
      <div className="rj-node-sub">{d.sub}</div>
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
      className="rj-fit-btn"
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
        kind: 'target', title: 'Target App',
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

    const mkMarker = (c: string) => ({
      type: MarkerType.ArrowClosed,
      color: c,
      width: 18,
      height: 18,
    })

    // 1. Runner → WAF (requête, toujours)
    const reqColor = state === 'unknown' ? '#6b7280' : color
    list.push({
      id: 'e-req',
      source: 'runner', sourceHandle: 'right',
      target: 'waf',    targetHandle: 'left',
      label: 'Requête',
      labelStyle: { fill: reqColor, fontSize: 9, fontWeight: 700 },
      labelBgStyle: { fill: '#0f1117', fillOpacity: 0.95, rx: 3, ry: 3 },
      labelBgPadding: [5, 4] as [number, number],
      animated: anim && state !== 'unknown',
      markerEnd: mkMarker(reqColor),
      style: { stroke: reqColor, strokeWidth: 2.5,
        ...(state === 'unknown' ? { strokeDasharray: '6 4' } : {}),
        filter: `drop-shadow(0 0 3px ${reqColor}60)`,
      },
    })

    const received = target.reached === true
    const interrupted = state === 'blocked' && target.reached === false
    const forwardColor = interrupted ? '#ef4444' : received ? color : '#8297b2'
    const fwdLabel = interrupted ? 'Bloqué' : received ? 'Transmis' : '?'
    list.push({
      id: 'e-waf-target',
      source: 'waf', sourceHandle: 'right',
      target: 'target', targetHandle: 'left',
      label: fwdLabel,
      labelStyle: { fill: forwardColor, fontSize: 9, fontWeight: 700 },
      labelBgStyle: { fill: '#0f1117', fillOpacity: 0.95, rx: 3, ry: 3 },
      labelBgPadding: [5, 4] as [number, number],
      animated: anim && received && target.reachedConfidence === 'confirmed',
      markerEnd: mkMarker(forwardColor),
      style: { stroke: forwardColor, strokeWidth: 2.5,
        ...(!received ? { strokeDasharray: '5 4' } : {}),
        filter: `drop-shadow(0 0 3px ${forwardColor}60)`,
      },
    })

    const { source, sourceConfidence, statusCode } = data.response
    if (source !== 'unknown' && sourceConfidence !== 'unknown' && statusCode != null) {
      list.push({
        id: 'e-return',
        type: 'returnArc',
        source, sourceHandle: 'bottom',
        target: 'runner', targetHandle: 'bottom-t',
        markerEnd: { type: MarkerType.ArrowClosed, color: source === 'waf' ? '#ef4444' : '#81d9aa', width: 16, height: 16 },
        data: {
          label: `HTTP ${statusCode} ← ${source === 'waf' ? 'WAF' : 'Target'}`,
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
    <div className="rj-container">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        edgeTypes={EDGE_TYPES}
        fitView
        fitViewOptions={{ padding: 0.18, includeHiddenNodes: false }}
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

      {/* Légende flottante — haut droit pour ne pas chevaucher l'arc de retour */}
      <div className="rj-legend">
        {(Object.entries(STATE_LABELS) as [RequestState, string][]).map(([s, label]) => (
          <span key={s} className="rj-legend-item" style={{ color: STATE_COLORS[s] }}>
            <span
              aria-hidden="true"
              className="rj-legend-line"
              style={{
                background: s === 'unknown' ? 'none' : STATE_COLORS[s],
                ...(s === 'unknown' ? { borderTop: `2px dashed ${STATE_COLORS[s]}`, opacity: 0.7 } : {}),
              }}
            />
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
