import type { Evidence, EventId, JourneyProjection, Locale, StudioCase, StudioEvent } from '@/lib/studioJourney'

export const labels = {
  fr: {
    investigation: 'Investigation', topology: 'Topologie', causal: 'Graphe causal', timeline: 'Chronologie', evidence: 'Preuves',
    request: 'Requête', response: 'Réponse', waf: 'WAF', confidence: 'Certitude', target: 'Cible applicative', score: 'Score',
    rule: 'Règle', rules: 'Règles déclenchées', sent: 'Émet la requête', unknownOrigin: 'Origine inconnue',
    logical: 'Échanges HTTP logiques · Données simulées', simulated: 'Simulation', pending: 'À venir', unknown: 'Indéterminé',
    state: { blocked: 'Bloqué', detected: 'Détecté', allowed: 'Autorisé', unknown: 'Inconnu' },
    segment: { traversed: 'Transmission documentée', 'not-executed': 'Transmission interrompue', unknown: 'Transmission indéterminée', future: 'Transmission à venir' },
    mode: { enforcement: 'Enforcement', 'detection-only': 'Détection seule', unknown: 'Mode inconnu' },
    receipt: { reached: 'Atteinte', 'not-reached': 'Non atteinte', unknown: 'Atteinte indéterminée' },
    grade: { observed: 'Observé (simulation)', inferred: 'Inféré', theoretical: 'Théorique', unknown: 'Indéterminé' },
  },
  en: {
    investigation: 'Investigation', topology: 'Topology', causal: 'Causal graph', timeline: 'Timeline', evidence: 'Evidence',
    request: 'Request', response: 'Response', waf: 'WAF', confidence: 'Confidence', target: 'Application target', score: 'Score',
    rule: 'Rule', rules: 'Matched rules', sent: 'Sends the request', unknownOrigin: 'Unknown origin',
    logical: 'Logical HTTP exchanges · Simulated data', simulated: 'Simulation', pending: 'Upcoming', unknown: 'Undetermined',
    state: { blocked: 'Blocked', detected: 'Detected', allowed: 'Allowed', unknown: 'Unknown' },
    segment: { traversed: 'Forwarding documented', 'not-executed': 'Forwarding stopped', unknown: 'Forwarding undetermined', future: 'Forwarding pending' },
    mode: { enforcement: 'Enforcement', 'detection-only': 'Detection only', unknown: 'Unknown mode' },
    receipt: { reached: 'Reached', 'not-reached': 'Not reached', unknown: 'Receipt undetermined' },
    grade: { observed: 'Observed (simulation)', inferred: 'Inferred', theoretical: 'Theoretical', unknown: 'Undetermined' },
  },
} as const

export function gradeText(grade: Evidence['grade'], locale: Locale) {
  return labels[locale].grade[grade]
}

export function verdict(trace: StudioCase, projection: JourneyProjection, locale: Locale) {
  return projection.decision === null ? labels[locale].pending : labels[locale].state[trace.state]
}

export function receiptText(trace: StudioCase, projection: JourneyProjection, locale: Locale) {
  const copy = labels[locale]
  return projection.targetReceipt ? copy.receipt[trace.target.receipt.value] : copy.pending
}

export function eventDetail(event: StudioEvent, trace: StudioCase, locale: Locale, compact = false) {
  const copy = labels[locale]
  switch (event.id) {
    case 'sent': return compact ? trace.request.method : `${trace.request.method} ${trace.request.path}`
    case 'transform': return compact ? '' : locale === 'fr' ? 'Décodage de l’URI' : 'URI decoding'
    case 'rules': return compact ? (trace.rules.find(rule => rule.role === 'contribution')?.id ?? '') : trace.rules.map(rule => rule.id).join(' · ')
    case 'score': return trace.score ? `${trace.score.total} / ${trace.score.threshold}` : copy.unknown
    case 'decide': return copy.state[trace.state]
    case 'received': return trace.response.status == null ? copy.unknown : `HTTP ${trace.response.status}${compact ? '' : ' ' + trace.response.reason}`
    default: return ''
  }
}

const eventLabels: Record<EventId, readonly [string, string]> = {
  sent: ['Émise', 'Sent'], ingress: ['Entrée WAF', 'WAF ingress'], transform: ['Décodage', 'Decode'],
  rules: ['Règles', 'Rules'], score: ['Score', 'Score'], decide: ['Décision', 'Decision'], forward: ['Envoi', 'Forward'],
  'target-receipt': ['Atteinte', 'Receipt'], 'target-response': ['Retour cible', 'Target reply'],
  'upstream-response': ['Inspect.', 'Inspect'], response: ['Réponse WAF', 'WAF reply'], received: ['Reçue', 'Received'],
}

export function shortEventLabel(event: EventId, locale: Locale) {
  return eventLabels[event][locale === 'fr' ? 0 : 1]
}

export function eventTone(event: EventId) {
  if (event === 'decide' || event === 'received' || event === 'response') return 'answer'
  if (event === 'rules' || event === 'score') return 'assessment'
  return event === 'transform' ? 'neutral' : 'transit'
}
