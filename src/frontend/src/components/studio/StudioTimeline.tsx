import { useId, useMemo } from 'react'
import { Background, Controls, MarkerType, Position, ReactFlow, type Edge, type Node } from '@xyflow/react'
import { ArrowDownRight, Ban, Clock3, FileText, Monitor, Server, Shield, Workflow } from 'lucide-react'
import type { EventId, Lane, Locale, StudioCase } from '@/lib/studioJourney'
import { eventDetail, eventTone, gradeText, labels, shortEventLabel } from './studioText'

export type TimelineView = 'lanes' | 'journal' | 'summary'
const lanes: Lane[] = ['runner', 'waf', 'target']
const laneIcons = { runner: Monitor, waf: Shield, target: Server }

type EventProps = {
  trace: StudioCase; locale: Locale; current: EventId | null; onSelect: (id: EventId) => void
}

export function StudioTimeline({ trace, locale, current, onSelect, view, setView }: EventProps & {
  view: TimelineView; setView: (view: TimelineView) => void
}) {
  const fr = locale === 'fr'
  const index = fr ? 0 : 1
  const titles = fr ? ['Chronologie d’inspection', 'Journal d’événements', 'Synthèse pédagogique'] : ['Inspection timeline', 'Event log', 'Learning summary']
  const active = current === null ? -1 : trace.events.findIndex(event => event.id === current)
  const uid = useId()
  const laneNames = { runner: 'Runner', waf: 'WAF', target: fr ? 'Cible' : 'Target' }
  const compact = trace.events.length > 9
  const laneHeight = 100 / 3
  const x = (n: number) => 6.5 + n * (87 / Math.max(trace.events.length - 1, 1))
  const y = (lane: Lane) => (lanes.indexOf(lane) + .5) * laneHeight
  const decisionReached = current === null || (trace.events.findIndex(event => event.id === 'decide') >= 0 && active >= trace.events.findIndex(event => event.id === 'decide'))
  return <section className="d5-timeline" aria-label={titles[0]}>
    <div className="d5-timeline-head">
      <div className="d5-timeline-tabs" role="group" aria-label={fr ? 'Vues de la chronologie' : 'Timeline views'}>{(['lanes', 'journal', 'summary'] as const).map((id, i) => <button key={id} onClick={() => setView(id)} aria-pressed={view === id}>{i === 0 && <Clock3 size={15}/>} {titles[i]}</button>)}</div>
      <span>{fr ? 'Ordre séquentiel' : 'Sequential order'}</span>
    </div>
    {view === 'lanes' && <div className="d5-timeline-content" data-compact={compact}>
      <div className="d5-lane-key">{lanes.map(lane => {
        const Icon = laneIcons[lane]
        return <div key={lane} data-lane={lane}><span><Icon size={20}/></span><div><strong>{laneNames[lane]}</strong><small>{lane === 'runner' ? trace.runner : lane === 'waf' ? trace.waf.engine : trace.target.address}</small></div></div>
      })}</div>
      <div className="d5-swimlanes">
        {lanes.map(lane => {
          const empty = !trace.events.some(event => event.lane === lane)
          const prevented = empty && lane === 'target' && decisionReached && trace.forward.value === 'not-executed'
          return <div key={lane} className={`d5-lane ${prevented ? 'hatched' : ''}`}>
            {empty && <span className="d5-lane-note">{prevented ? <Ban size={15}/> : <ArrowDownRight size={14}/>}
              {prevented ? (fr ? 'Transmission non exécutée — cible non atteinte (inféré)' : 'Forwarding did not occur — target not reached (inferred)')
                : trace.forward.value === 'not-executed' ? (fr ? 'Réception en attente' : 'Receipt pending')
                : fr ? 'Événement non documenté dans ce couloir' : 'No documented event in this lane'}
            </span>}
          </div>
        })}
        <svg className="d5-timeline-links" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
          <defs><marker id={uid} markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0 6 3 0 6Z" fill="#6996bc"/></marker></defs>
          {trace.events.flatMap((event, i) => event.causedBy.map(cause => {
            const from = trace.events.findIndex(candidate => candidate.id === cause)
            const a = x(from) * 10
            const b = x(i) * 10
            const ya = y(trace.events[from].lane)
            const yb = y(event.lane)
            return <path key={cause + event.id} d={`M${a} ${ya} C${(a+b)/2} ${ya},${(a+b)/2} ${yb},${b} ${yb}`} markerEnd={`url(#${uid})`}/>
          }))}
        </svg>
        <div className="d5-event-board">{trace.events.map((event, i) => {
          const state = active < 0 ? 'overview' : i === active ? 'current' : i < active ? 'past' : 'future'
          const detail = eventDetail(event, trace, locale, true)
          return <button key={event.id} data-event={event.id} data-tone={eventTone(event.id)} data-status={state} className="d5-event-chip"
            style={{ left: `${x(i)}%`, top: `${y(event.lane)}%`, width: `${Math.min(14, 86 / Math.max(trace.events.length - 1, 1))}%` }}
            aria-current={state === 'current' ? 'step' : undefined} aria-label={`${i + 1}. ${laneNames[event.lane]} · ${event.label[index]}`}
            title={`${event.label[index]}${detail ? ` · ${detail}` : ''}`} onClick={() => onSelect(event.id)}>
            <span className="d5-event-number">{i + 1}</span><span className="d5-event-label"><strong>{shortEventLabel(event.id, locale)}</strong>{detail && <small>{detail}</small>}</span>
          </button>
        })}</div>
      </div>
      <ol className="d5-mobile-events">{trace.events.map((event, i) => <li key={event.id}>
        <button onClick={() => onSelect(event.id)} aria-current={current === event.id ? 'step' : undefined}><span>{i + 1}. {laneNames[event.lane]}</span> {event.label[index]}</button>
      </li>)}</ol>
    </div>}
    {view === 'journal' && <ol className="d5-event-log">{trace.events.map((event, i) => <li key={event.id}>
      <button onClick={() => onSelect(event.id)} aria-current={current === event.id ? 'step' : undefined}><span>{String(i + 1).padStart(2, '0')} · {laneNames[event.lane]}</span><strong>{event.label[index]}</strong><small>{gradeText(event.evidence.grade, locale)}</small></button>
    </li>)}</ol>}
    {view === 'summary' && <div className="d5-summary-text"><FileText size={23}/><div><strong>{trace.title[index]} · {labels[locale].simulated}</strong><p>{trace.summary[index]}</p><p>{fr ? 'La réception par la cible décrit le chemin de la requête. Une éventuelle compromission exige des preuves distinctes.' : 'Target receipt describes the request path. Establishing compromise requires separate evidence.'}</p></div></div>}
  </section>
}

export function StudioCausal({ trace, locale, current, onSelect }: EventProps) {
  const fr = locale === 'fr'
  const index = fr ? 0 : 1
  const nodes = useMemo((): Node[] => trace.events.map((event, i) => ({
    id: event.id, data: { label: `${i + 1} · ${event.label[index]}` },
    position: { x: 200 * i, y: 82 * lanes.indexOf(event.lane) },
    sourcePosition: Position.Right, targetPosition: Position.Left,
    selected: current === event.id, ariaLabel: `${event.label[index]} · ${gradeText(event.evidence.grade, locale)}`,
    className: 'd5-causal-node', draggable: false,
  })), [trace, current, index, locale])
  const edges = useMemo((): Edge[] => trace.events.flatMap(event => event.causedBy.map(cause => ({
    id: cause + event.id, source: cause, target: event.id, type: 'smoothstep', markerEnd: { type: MarkerType.ArrowClosed, color: '#78a4c8' },
  }))), [trace])
  return <section className="d5-causal" aria-label={labels[locale].causal}>
    <h2><Workflow size={19}/> {labels[locale].causal}</h2>
    <p>{fr ? 'Relations documentées ou inférées dans la trace simulée.' : 'Documented or inferred relationships in the simulated trace.'}</p>
    <div className="d5-causal-canvas" onKeyDownCapture={event => {
      if (event.key !== 'Enter' && event.key !== ' ') return
      const id = (event.target as HTMLElement).closest<HTMLElement>('.react-flow__node')?.dataset.id
      const candidate = trace.events.find(item => item.id === id)
      if (candidate) { event.preventDefault(); onSelect(candidate.id) }
    }}><ReactFlow key={trace.title[0]} nodes={nodes} edges={edges}
      fitView fitViewOptions={{ padding: .16 }} minZoom={.22} maxZoom={2}
      nodesConnectable={false} nodesDraggable={false} onNodeClick={(_, node) => onSelect(node.id as EventId)}
      proOptions={{ hideAttribution: true }}><Background gap={24} color="#254564"/><Controls aria-label="" showInteractive={false}/></ReactFlow></div>
    <ol className="d5-causal-list">{trace.events.map(event => <li key={event.id}>
      <button onClick={() => onSelect(event.id)} aria-current={current === event.id ? 'step' : undefined}>{event.label[index]}</button>
      <span>{event.causedBy.length ? event.causedBy.map(id => trace.events.find(e => e.id === id)?.label[index]).join(' · ') : (fr ? 'Lien antérieur non documenté' : 'No documented predecessor')}</span>
    </li>)}</ol>
  </section>
}
