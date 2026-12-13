import type { RequestState } from './journey'

export type Locale = 'fr' | 'en'
export type Text = readonly [fr: string, en: string]
export type Lane = 'runner' | 'waf' | 'target'
export type EventId = 'sent' | 'ingress' | 'transform' | 'rules' | 'score' | 'decide'
  | 'forward' | 'target-receipt' | 'target-response' | 'upstream-response' | 'response' | 'received'
export type Evidence = { grade: 'observed' | 'inferred' | 'theoretical' | 'unknown'; source: Text }
type Finding<T> = { value: T; evidence: Evidence }
type Header = readonly [name: string, value: string]
type Rule = { id: string; label: Text; severity: string; evidence: Evidence } & (
  { role: 'contribution'; points: number } | { role: 'evaluation' }
)
type Segment = 'traversed' | 'not-executed' | 'unknown' | 'future'
export type StudioEvent = {
  id: EventId; lane: Lane; label: Text; causedBy: readonly EventId[]; evidence: Evidence
}

export type StudioCase = {
  state: RequestState
  title: Text
  summary: Text
  runner: string
  request: { method: string; path: string; headers: readonly Header[]; example: string }
  waf: { engine: string; version: string; ruleset?: string; mode: 'enforcement' | 'detection-only' | 'unknown' }
  detection: 'detected' | 'none-observed' | 'unknown'
  decision: Finding<'pass' | 'block' | 'unknown'>
  blockPhase?: 'before-forward' | 'after-forward' | 'response' | 'unknown'
  rules: readonly Rule[]
  score?: { total: number; threshold: number; direction: 'inbound' | 'outbound'; evidence: Evidence }
  transformations: readonly { input: string; output: string; label: Text; evidence: Evidence }[]
  target: { address: string; receipt: Finding<'reached' | 'not-reached' | 'unknown'> }
  forward: Finding<Exclude<Segment, 'future'>>
  response: { status: number | null; reason: string; source: Finding<'waf' | 'target' | 'unknown'>; headers: readonly Header[]; excerpt: string }
  events: readonly StudioEvent[]
}

const runner: Evidence = { grade: 'observed', source: ['Journal Runner de démonstration', 'Demonstration Runner log'] }
const waf: Evidence = { grade: 'observed', source: ['Événement moteur de démonstration', 'Demonstration engine event'] }
const target: Evidence = { grade: 'observed', source: ['Journal applicatif de démonstration', 'Demonstration application log'] }
const inferred: Evidence = { grade: 'inferred', source: ['Décision avant transmission dans la trace simulée', 'Pre-forward decision in the simulated trace'] }
const theoretical: Evidence = { grade: 'theoretical', source: ['Transformation décrite par le jeu de règles', 'Transformation described by the ruleset'] }
const missing: Evidence = { grade: 'unknown', source: ['Preuve indisponible', 'Evidence unavailable'] }

const event = (id: EventId, lane: Lane, label: Text, evidence: Evidence, ...causedBy: EventId[]): StudioEvent =>
  ({ id, lane, label, evidence, causedBy })
const sent = event('sent', 'runner', ['Émission', 'Sent'], runner)
const ingress = event('ingress', 'waf', ['Réception WAF', 'WAF receipt'], waf, 'sent')
const rules = event('rules', 'waf', ['Évaluation des règles', 'Rule evaluation'], waf, 'ingress')
const scoreStep = event('score', 'waf', ['Score d’anomalie', 'Anomaly score'], waf, 'rules')
const decide = (after: EventId) => event('decide', 'waf', ['Décision', 'Decision'], waf, after)
const forward = (after: EventId) => event('forward', 'waf', ['Transmission', 'Forwarding'], waf, after)
const targetReceipt = event('target-receipt', 'target', ['Réception cible', 'Target receipt'], target, 'forward')
const upstream = event('target-response', 'target', ['Réponse cible', 'Target response'], target, 'target-receipt')
const outbound = event('upstream-response', 'waf', ['Inspection de la réponse', 'Response inspection'], waf, 'target-response')
const wafResponse = event('response', 'waf', ['Réponse WAF', 'WAF response'], waf, 'decide')
const received = (cause?: EventId) => event('received', 'runner', ['Réponse reçue', 'Response received'], runner, ...(cause ? [cause] : []))

const base = {
  runner: '172.20.0.1',
  request: { method: 'GET', path: '/.%67it/config', headers: [['Host', 'app.internal'], ['Accept', 'text/plain']], example: 'WAF-NORM-001' },
  waf: { engine: 'ModSecurity', version: '3.0.12', ruleset: 'CRS 3.3', mode: 'enforcement' },
} satisfies Pick<StudioCase, 'runner' | 'request' | 'waf'>
const address = 'app.internal:8080'
const normalisation = { input: '/.%67it/config', output: '/.git/config', label: ['Décodage de l’URI', 'URI decoding'] as const, evidence: theoretical }
const restricted: Rule = { id: '930130', label: ['Restricted File Access Attempt', 'Restricted File Access Attempt'], severity: 'CRITICAL', role: 'contribution', points: 5, evidence: waf }
const inbound: Rule = { id: '949110', label: ['Évaluation du seuil entrant', 'Inbound threshold evaluation'], severity: 'CRITICAL', role: 'evaluation', evidence: waf }
const responseBlocked = { status: 403, reason: 'Forbidden', source: { value: 'waf', evidence: waf }, headers: [['Content-Type', 'text/plain']], excerpt: 'Forbidden' } as const
const responseAllowed = { status: 200, reason: 'OK', source: { value: 'target', evidence: target }, headers: [['Content-Type', 'text/plain']], excerpt: 'OK' } as const
const responseUnknown = { status: 403, reason: 'Forbidden', source: { value: 'unknown', evidence: missing }, headers: [], excerpt: '' } as const
const inboundScore = { total: 5, threshold: 5, direction: 'inbound', evidence: waf } as const
const reached = { address, receipt: { value: 'reached', evidence: target } } as const
const receiptUnknown = { address, receipt: { value: 'unknown', evidence: missing } } as const
const block = { value: 'block', evidence: waf } as const
const pass = { value: 'pass', evidence: waf } as const
const traversed = { value: 'traversed', evidence: waf } as const
const forwardUnknown = { value: 'unknown', evidence: missing } as const

const blocked: StudioCase = {
  ...base, state: 'blocked', title: ['Avant transmission', 'Before forwarding'],
  summary: ['Le score entrant atteint le seuil. Le WAF interrompt la transmission et renvoie un HTTP 403. La non-réception par la cible est inférée.', 'The inbound score reaches the threshold. The WAF interrupts forwarding and returns HTTP 403. Non-receipt at the target is inferred.'],
  detection: 'detected', decision: block, blockPhase: 'before-forward', rules: [restricted, inbound], score: inboundScore,
  transformations: [normalisation], target: { address, receipt: { value: 'not-reached', evidence: inferred } },
  forward: { value: 'not-executed', evidence: inferred }, response: responseBlocked,
  events: [sent, ingress, event('transform', 'waf', ['Normalisation', 'Normalisation'], theoretical, 'ingress'),
    { ...rules, causedBy: ['transform'] }, scoreStep, decide('score'), wafResponse, received('response')],
}

export const studioCases = {
  blocked,
  allowed: {
    ...base, state: 'allowed', title: ['Chemin autorisé', 'Allowed path'],
    summary: ['Le moteur a autorisé la requête dans cette simulation. La réception par la cible et l’origine applicative du HTTP 200 sont documentées.', 'The engine allowed the request in this simulation. Target receipt and the application origin of the HTTP 200 are documented.'],
    request: { ...base.request, path: '/api/status', example: 'WAF-DEMO-OK' },
    detection: 'none-observed', decision: pass, rules: [], score: { ...inboundScore, total: 0 },
    transformations: [], target: reached, forward: traversed, response: responseAllowed,
    events: [sent, ingress, rules, scoreStep, decide('score'), forward('decide'), targetReceipt, upstream, received('target-response')],
  },
  detected: {
    ...base, state: 'detected', title: ['Détection seule', 'Detection only'],
    summary: ['Une règle a contribué au score. Le moteur est en mode détection seule et la cible a reçu la requête malgré le seuil atteint.', 'A rule contributed to the score. The engine is in detection-only mode and the target received the request despite the score reaching the threshold.'],
    waf: { ...base.waf, mode: 'detection-only' }, detection: 'detected', decision: pass, rules: [restricted], score: inboundScore,
    transformations: [{ ...normalisation, evidence: waf }], target: reached, forward: traversed, response: responseAllowed,
    events: [sent, ingress, event('transform', 'waf', ['Normalisation', 'Normalisation'], waf, 'ingress'),
      { ...rules, causedBy: ['transform'] }, scoreStep, decide('score'), forward('decide'), targetReceipt, upstream, received('target-response')],
  },
  unknown: {
    ...base, state: 'unknown', title: ['Télémétrie partielle', 'Partial telemetry'],
    summary: ['Le Runner a reçu un HTTP 403. La décision du WAF, la détection, la transmission et l’origine de la réponse sont indéterminées.', 'The Runner received HTTP 403. The WAF decision, detection, forwarding and the response origin are undetermined.'],
    request: { ...base.request, path: '/api/health', example: 'WAF-DEMO-UNKNOWN' },
    waf: { engine: 'WAF', version: '', mode: 'unknown' }, detection: 'unknown', decision: { value: 'unknown', evidence: missing },
    rules: [], transformations: [], target: receiptUnknown, forward: forwardUnknown, response: responseUnknown,
    events: [sent, received()],
  },
  afterForward: {
    ...blocked, title: ['Après transmission', 'After forwarding'],
    summary: ['Les preuves simulées montrent un début de transmission puis une décision de blocage. La réception par la cible reste indéterminée.', 'Simulated evidence shows forwarding started and a subsequent block decision. Target receipt is undetermined.'],
    waf: { engine: 'Demo WAF', version: '1.0', mode: 'enforcement' }, blockPhase: 'after-forward',
    detection: 'unknown', rules: [], score: undefined, transformations: [], target: receiptUnknown, forward: traversed,
    events: [sent, ingress, forward('ingress'), decide('forward'), wafResponse, received('response')],
  },
  onResponse: {
    ...blocked, title: ['En phase de réponse', 'During response inspection'],
    summary: ['La cible a reçu la requête et émis une réponse. Le WAF interrompt le retour applicatif et génère le HTTP 403 reçu par le Runner.', 'The target received the request and sent a response. The WAF interrupts the application response and generates the HTTP 403 received by the Runner.'],
    blockPhase: 'response', target: reached, forward: traversed, transformations: [],
    rules: [
      { id: '953100', label: ['Contribution sortante de démonstration', 'Demonstration outbound contribution'], role: 'contribution', points: 5, severity: 'CRITICAL', evidence: waf },
      { id: '959100', label: ['Évaluation du seuil sortant', 'Outbound threshold evaluation'], role: 'evaluation', severity: 'CRITICAL', evidence: waf },
    ],
    score: { ...inboundScore, direction: 'outbound' },
    events: [sent, ingress, forward('ingress'), targetReceipt, upstream, outbound, { ...rules, causedBy: ['upstream-response'] }, scoreStep, decide('score'), wafResponse, received('response')],
  },
  phaseUnknown: {
    ...blocked, title: ['Phase inconnue', 'Unknown phase'],
    summary: ['Un événement moteur indique un blocage. La phase, la réception par la cible et l’origine du HTTP 403 restent inconnues.', 'An engine event reports a block. The phase, target receipt and the HTTP 403 origin remain unknown.'],
    blockPhase: 'unknown', detection: 'unknown', rules: [], score: undefined, transformations: [],
    target: receiptUnknown, forward: forwardUnknown, response: responseUnknown,
    events: [sent, ingress, decide('ingress'), received()],
  },
} satisfies Record<string, StudioCase>

export type ScenarioId = keyof typeof studioCases
export type JourneyProjection = ReturnType<typeof projectJourney>

export function projectJourney(trace: StudioCase, current: EventId | null) {
  const index = current === null ? trace.events.length - 1 : trace.events.findIndex(event => event.id === current)
  const has = (id: EventId) => {
    const eventIndex = trace.events.findIndex(event => event.id === id)
    return eventIndex >= 0 && eventIndex <= index
  }
  const done = index === trace.events.length - 1
  const forward: Segment = has('forward') ? trace.forward.value
    : has('decide') && trace.forward.value === 'not-executed' ? 'not-executed'
    : done ? trace.forward.value : 'future'
  const returnFrom = has('response') && trace.response.source.value === 'waf' ? 'waf'
    : has('target-response') && trace.response.source.value === 'target' ? 'target' : null
  return {
    done, forward, returnFrom,
    ingress: (has('ingress') ? 'traversed' : done ? 'unknown' : 'future') as Segment,
    upstreamResponse: (has('upstream-response') || returnFrom === 'target' ? 'traversed' : done && forward === 'not-executed' ? 'not-executed' : done ? 'unknown' : 'future') as Segment,
    responseDelivered: has('received'),
    status: has('received') ? trace.response.status : null,
    responseStatus: has('received') || returnFrom ? trace.response.status : null,
    decision: has('decide') || done ? trace.decision.value : null,
    detection: has('rules') || done ? trace.detection : null,
    scoreVisible: has('score'),
    targetReceipt: has('target-receipt') || done || forward === 'not-executed' ? trace.target.receipt.value : null,
    transformationVisible: has('transform'),
    rulesVisible: has('rules'),
  }
}

// eslint-disable-next-line no-control-regex -- render invisible controls visibly in untrusted HTTP text.
const invisibleControls = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F\u202A-\u202E\u2066-\u2069]/gu
const sensitiveHeader = /^(authorization|proxy-authorization|cookie|set-cookie|x-api-key|x-auth-token)$/i

export function safeExcerpt(value: string, limit = 2048) {
  return (value.length > limit ? value.slice(0, limit - 1) + '…' : value).replace(invisibleControls, '�')
}

export function safeHttpHeaders(headers: readonly Header[]): Header[] {
  return headers.slice(0, 40)
    .filter(([name]) => /^[A-Za-z0-9!#$%&'*+.^_`|~-]{1,100}$/.test(name))
    .map(([name, value]) => [name, sensitiveHeader.test(name) ? '•••' : safeExcerpt(value, 512)])
}
