import type { ReactNode } from 'react'
import { BadgeCheck, CircleHelp, FileSearch, Info, ShieldAlert, ShieldCheck } from 'lucide-react'
import { safeExcerpt, safeHttpHeaders, type Evidence, type EventId, type JourneyProjection, type Locale, type StudioCase } from '@/lib/studioJourney'
import { gradeText, labels, receiptText, verdict } from './studioText'

export type InspectorTab = 'request' | 'waf' | 'evidence' | 'response' | 'confidence'
const tabs: InspectorTab[] = ['request', 'waf', 'evidence', 'response', 'confidence']

function Row({ label, children }: { label: string; children: ReactNode }) {
  return <div className="d5-inspector-row"><dt>{label}</dt><dd>{children}</dd></div>
}

function EvidenceTag({ evidence, locale }: { evidence: Evidence; locale: Locale }) {
  return <span className="d5-evidence-tag" data-grade={evidence.grade}>{gradeText(evidence.grade, locale)}</span>
}

function HeaderRows({ items }: { items: StudioCase['request']['headers'] }) {
  return <>{safeHttpHeaders(items).map(([name, value], i) => <Row key={name + i} label={name}><code>{value}</code></Row>)}</>
}

export function StudioInspector({ trace, projection, current, locale, tab, setTab, standalone }: {
  trace: StudioCase; projection: JourneyProjection; current: EventId | null; locale: Locale;
  tab: InspectorTab; setTab: (tab: InspectorTab) => void; standalone: boolean
}) {
  const copy = labels[locale]
  const fr = locale === 'fr'
  const idx = fr ? 0 : 1
  const txt = (a: string, b: string) => fr ? a : b
  const state = projection.decision === null ? 'future' : trace.state
  const matched = projection.rulesVisible ? trace.rules : []
  const primary = matched.find(rule => rule.role === 'contribution')
  const activeEvent = trace.events.find(event => event.id === current)
  const score = projection.scoreVisible ? trace.score : undefined
  const sourceShown = projection.returnFrom ?? (projection.responseDelivered ? 'unknown' : null)
  const source = sourceShown === 'waf' ? 'WAF' : sourceShown === 'target' ? copy.target : sourceShown === 'unknown' ? copy.unknownOrigin : copy.pending
  const transmissions = projection.forward === 'traversed' || projection.forward === 'not-executed' ? trace.forward.evidence : undefined
  const decisionIcon = state === 'blocked' ? ShieldAlert : state === 'allowed' ? ShieldCheck : state === 'detected' ? FileSearch : CircleHelp
  const VerdictIcon = decisionIcon
  const detection = projection.detection === 'detected' ? txt('Détection documentée', 'Detection documented')
    : projection.detection === 'none-observed' ? txt('Aucune règle relevée dans cette simulation', 'No rule matches in this simulation')
      : projection.detection === 'unknown' ? txt('Détection indéterminée', 'Detection undetermined') : copy.pending
  const blockTiming = activeEvent && projection.decision !== 'block' ? copy.pending : trace.title[idx]

  return <aside className={`d5-inspector ${standalone ? 'standalone' : ''}`} aria-label={txt('Inspecteur contextuel', 'Context inspector')}>
    <section className="d5-synthesis" data-verdict={state}>
      <h2><VerdictIcon size={25}/> {verdict(trace, projection, locale)}</h2>
      <p>{activeEvent ? <><b>{activeEvent.label[idx]}</b> · {activeEvent.evidence.source[idx]}</> : trace.summary[idx]}</p>
      <div className="d5-score-row"><span>{txt('Score d’anomalie', 'Anomaly score')}</span>
        {score ? <><span className="d5-score-meter" aria-hidden="true"><i style={{ width: `${score.threshold > 0 ? Math.min(100, 100 * score.total / score.threshold) : 100}%` }}/></span><strong>{score.total} / {score.threshold}</strong></> : <strong>{projection.done ? copy.unknown : copy.pending}</strong>}
      </div>
      {primary && <div className="d5-primary-rule"><span><code>{primary.id}</code><b>{primary.severity}</b><em>+{primary.points} pts</em></span><p>{primary.label[idx]}</p></div>}
    </section>
    <div className="d5-inspector-tabs" role="group" aria-label={txt('Détails de l’inspecteur', 'Inspector details')}>
      {tabs.map(id => <button key={id} onClick={() => setTab(id)} aria-pressed={tab === id}>{copy[id]}</button>)}
    </div>
    <section className="d5-inspector-content" aria-label={copy[tab]} tabIndex={0}>
      {tab === 'request' && <>
        <h3>{txt('En-têtes', 'Headers')}</h3>
        <dl><Row label={txt('Méthode', 'Method')}><code>{trace.request.method}</code></Row><Row label="URI"><code className="d5-uri">{safeExcerpt(trace.request.path)}</code></Row><HeaderRows items={trace.request.headers}/></dl>
        <h3>{txt('Contexte', 'Context')}</h3><dl><Row label={txt('Exemple', 'Example')}><code>{trace.request.example}</code></Row><Row label={txt('Scénario', 'Scenario')}>{trace.title[idx]}</Row></dl>
        {projection.transformationVisible && trace.transformations.map(item => <div className="d5-info" key={item.label[0]}><Info size={19}/><div>
          <strong>{item.label[idx]}</strong><p><code>{safeExcerpt(item.input)}</code> → <code>{safeExcerpt(item.output)}</code></p><EvidenceTag evidence={item.evidence} locale={locale}/>
        </div></div>)}
      </>}
      {tab === 'waf' && <>
        <h3>{txt('Moteur et décision', 'Engine and decision')}</h3><dl>
          <Row label={txt('Moteur', 'Engine')}>{trace.waf.engine} {trace.waf.version}</Row>
          <Row label="Mode">{copy.mode[trace.waf.mode]}</Row><Row label={txt('Décision', 'Decision')}>{verdict(trace, projection, locale)}</Row>
          {trace.blockPhase && <Row label={txt('Phase de blocage', 'Blocking phase')}>{blockTiming}</Row>}
          <Row label={txt('Détection', 'Detection')}>{detection}</Row>
          {score && <Row label={txt('Score / seuil', 'Score / threshold')}>{score.total} / {score.threshold} ({score.direction === 'inbound' ? txt('entrant', 'inbound') : txt('sortant', 'outbound')})</Row>}
        </dl>
        <h3>{copy.rules}</h3>
        {matched.length ? <ul className="d5-rule-list">{matched.map(rule => <li key={rule.id}><span><code>{rule.id}</code><b>{rule.role === 'contribution' ? `+${rule.points} pts` : txt('Évaluation du seuil', 'Threshold evaluation')}</b></span><p>{rule.label[idx]}</p></li>)}</ul> : <p>{detection}</p>}
      </>}
      {tab === 'evidence' && <>
        <h3>{txt('Provenance', 'Provenance')}</h3>
        <ul className="d5-evidence-list">{trace.events.slice(0, current === null ? undefined : trace.events.findIndex(event => event.id === current) + 1).map(event =>
          <li key={event.id} data-active={event.id === current}><strong>{event.label[idx]}</strong><p>{event.evidence.source[idx]}</p><EvidenceTag evidence={event.evidence} locale={locale}/></li>)}</ul>
      </>}
      {tab === 'response' && <>
        <h3>{copy.response} HTTP</h3><dl>
          <Row label={txt('Reçue par le Runner', 'Received by Runner')}>{projection.responseDelivered ? txt('Oui', 'Yes') : copy.pending}</Row>
          <Row label="HTTP">{projection.responseStatus ?? (projection.responseDelivered ? copy.unknown : copy.pending)}</Row>
          <Row label={txt('Origine', 'Origin')}>{source}</Row>
          {sourceShown && <Row label={copy.confidence}><EvidenceTag evidence={trace.response.source.evidence} locale={locale}/></Row>}
          {projection.responseDelivered && <HeaderRows items={trace.response.headers}/>}
        </dl>
        {projection.responseDelivered && trace.response.excerpt && <pre>{safeExcerpt(trace.response.excerpt)}</pre>}
        {projection.responseDelivered && !projection.returnFrom && <p className="d5-info"><Info size={18}/>{txt('Le code HTTP seul ne permet pas d’attribuer la réponse.', 'The HTTP status alone cannot establish response origin.')}</p>}
      </>}
      {tab === 'confidence' && <>
        <h3>{copy.confidence}</h3><dl>
          <Row label={txt('Décision WAF', 'WAF decision')}>{projection.decision === null ? copy.pending : <EvidenceTag evidence={trace.decision.evidence} locale={locale}/>}</Row>
          <Row label={txt('Transmission', 'Forwarding')}>{transmissions ? <EvidenceTag evidence={transmissions} locale={locale}/> : projection.done ? copy.unknown : copy.pending}</Row>
          <Row label={copy.target}>{receiptText(trace, projection, locale)}{projection.targetReceipt && <><br/><EvidenceTag evidence={trace.target.receipt.evidence} locale={locale}/></>}</Row>
          <Row label={txt('Origine de la réponse', 'Response origin')}>{sourceShown ? <EvidenceTag evidence={trace.response.source.evidence} locale={locale}/> : copy.pending}</Row>
        </dl>
        <p className="d5-info"><BadgeCheck size={18}/>{txt('L’atteinte de la cible indique une réception dans la trace. Aucune conclusion de compromission n’est établie.', 'Target reach indicates receipt in the trace. Compromise remains unestablished.')}</p>
      </>}
    </section>
  </aside>
}
