import { useState, useEffect, useRef, useCallback } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import './Investigation.css'
import { RequestJourney, type RequestState } from '@/components/app/RequestJourney'
import { UnknownIndicator } from '@/components/app/UnknownIndicator'
import { PageHeader } from '@/components/app/PageHeader'
import type { JourneyData, JourneyRule } from '@/lib/journey'
import { STATE_LABELS, CONFIDENCE_LABELS } from '@/lib/journey'
import { apiFetch, ApiResponseError, IS_SIMULATED } from '@/lib/dataProvider'
import { EncoderDecoder } from '@/components/app/EncoderDecoder'
import { PayloadLibrary, type PayloadItem } from '@/components/app/PayloadLibrary'
import { FuzzerTab } from '@/components/app/FuzzerTab'
import { MatchReplace, useMatchReplace, applyRules } from '@/components/app/MatchReplace'
import { VerdictBadge } from '@/components/app/VerdictBadge'
import { WafConfigPanel } from '@/components/app/WafConfigPanel'

const TAG_COLORS: Record<string, string> = {
  red: '#ef4444',
  yellow: '#eab308',
  green: '#22c55e',
}

// ─── Données fictives ─────────────────────────────────────────────────────────

function makeData(state: RequestState): JourneyData {
  const blocked  = state === 'blocked'
  const detected = state === 'detected'
  const unknown  = state === 'unknown'
  const allowed  = state === 'allowed'

  return {
    request: {
      id: 'REQ-2847', campaignId: 'CAMP-SQLi-01',
      method: 'GET',
      uri: allowed ? '/api/users/42' : '/.%67it/config',
      originalPath: allowed || unknown ? undefined : '/.%67it/config',
      normalizedPath: allowed || unknown ? undefined : '/.git/config',
      headers: {
        Host: 'app.local:8080',
        'User-Agent': 'waf-runner/1.0',
        Accept: 'text/plain',
      },
    },
    waf: {
      engine: 'ModSecurity', version: '3.0.12',
      rulesTriggered: (allowed || unknown) ? [] : [
        {
          id: 'rule-930130', description: 'Restricted File Access Attempt',
          role: 'contribution', score: 5, phase: 2,
          evidence: '/.%67it/config', owaspRef: 'A05:2021', cweRef: 'CWE-22',
        },
        ...(blocked ? [{
          id: 'rule-949110', description: 'Inbound Anomaly Score Exceeded',
          role: 'evaluation' as const, phase: 2, evidence: 'score 5 ≥ seuil 5',
        }] : []),
      ],
      anomalyScore: allowed ? 0 : unknown ? undefined : 5,
      anomalyThreshold: unknown ? undefined : 5,
      decision: state,
      decisionConfidence: unknown ? 'unknown' : blocked ? 'confirmed' : 'inferred',
      decisionReason: blocked
        ? 'Score d\'anomalie (5) égal au seuil. Réponse WAF 403 retournée au runner.'
        : detected
        ? 'Score (5) au seuil (5). Le mode détection seule permet la transmission.'
        : unknown
        ? 'Aucun signal WAF. Code HTTP 403 reçu — origine non confirmée.'
        : 'Score nul. Aucune règle déclenchée. Trafic autorisé.',
    },
    target: {
      url: 'app.local:8080',
      reached: blocked ? false : unknown ? null : true,
      reachedConfidence: unknown ? 'unknown' : 'inferred',
    },
    response: {
      statusCode: allowed || detected ? 200 : 403,
      source: blocked ? 'waf' : (allowed || detected) ? 'target' : 'unknown',
      sourceConfidence: blocked ? 'confirmed' : (allowed || detected) ? 'inferred' : 'unknown',
      headers: blocked
        ? { 'Content-Type': 'text/html', 'X-WAF-Action': 'block' }
        : allowed ? { 'Content-Type': 'application/json' } : undefined,
      bodyExcerpt: blocked
        ? '<!DOCTYPE html>…403 Forbidden — ModSecurity…'
        : allowed
        ? '{"id":42,"name":"Alice"}'
        : detected
        ? 'OK'
        : undefined,
    },
  }
}

// ─── Panneaux inférieurs ──────────────────────────────────────────────────────

function PanelSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="inv-section">
      <div className="inv-section-title">{title}</div>
      {children}
    </div>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="inv-row">
      <span className="inv-row-label">{label}</span>
      <span className="inv-row-value">{value ?? <UnknownIndicator />}</span>
    </div>
  )
}

function MonoBlock({ children }: { children: React.ReactNode }) {
  return <div className="inv-mono">{children}</div>
}

function ConfidencePill({ level }: { level: 'confirmed' | 'inferred' | 'unknown' }) {
  return (
    <span className="inv-pill" data-level={level}>
      {CONFIDENCE_LABELS[level]}
    </span>
  )
}

function RuleRow({ rule }: { rule: JourneyRule }) {
  return (
    <div className="inv-rule">
      <div className="inv-rule-header">
        <code className="inv-rule-id">{rule.id}</code>
        <span className="inv-rule-meta">
          {rule.role === 'evaluation' ? 'Évaluation du seuil' : rule.score != null ? `Contribution : +${rule.score}` : null}
          {rule.phase != null && ` · Phase ${rule.phase}`}
        </span>
      </div>
      {rule.description && (
        <div className="inv-rule-desc">{rule.description}</div>
      )}
      {rule.evidence && (
        <code className="inv-rule-evidence">{rule.evidence}</code>
      )}
      {(rule.owaspRef || rule.cweRef) && (
        <div className="inv-rule-tags">
          {rule.owaspRef && <span className="inv-rule-tag">OWASP {rule.owaspRef}</span>}
          {rule.cweRef && <span className="inv-rule-tag">{rule.cweRef}</span>}
        </div>
      )}
    </div>
  )
}

/** Panneau Runner — ce qui a été envoyé et reçu en retour */
function RunnerPanel({ data }: { data: JourneyData }) {
  const { request, response } = data

  return (
    <div className="inv-panel">
      <PanelSection title="Runner — Envoi">
        {/* Méthode + ressource en avant */}
        <div className="inv-request-header">
          <code className="inv-method">{request.method}</code>
          <code className="inv-uri">{request.uri}</code>
        </div>

        {request.originalPath && request.normalizedPath &&
          request.originalPath !== request.normalizedPath && (
          <>
            <Row label="Chemin brut (WAF)" value={<code className="inv-code-warn">{request.originalPath}</code>} />
            <Row label="Transformation" value={<code className="inv-code-muted">{request.normalizedPath}</code>} />
            <div className="inv-norm-warning">
              ⚠ Écart de normalisation — WAF-NORM-001
            </div>
          </>
        )}

        {request.headers && Object.keys(request.headers).length > 0 && (
          <div className="inv-block-gap">
            <div className="inv-sublabel">En-têtes</div>
            <MonoBlock>
              {Object.entries(request.headers).map(([k, v]) => (
                <div key={k}><span className="inv-mono-key">{k}</span>: {v}</div>
              ))}
            </MonoBlock>
          </div>
        )}

        {request.bodyExcerpt && (
          <div className="inv-block-gap">
            <div className="inv-sublabel">Corps</div>
            <MonoBlock>{request.bodyExcerpt}</MonoBlock>
          </div>
        )}
      </PanelSection>

      <PanelSection title="Réponse reçue">
        <Row
          label="Code HTTP"
          value={response.statusCode != null
            ? <strong>{response.statusCode}</strong>
            : <UnknownIndicator />}
        />
        <Row
          label="Source"
          value={
            <span className="flex gap-1.5 items-center">
              {response.source === 'unknown'
                ? <UnknownIndicator label="Non confirmée" />
                : <span className="inv-source" data-source={response.source}>
                    {response.source === 'waf' ? 'WAF (blocage)' : 'Application cible'}
                  </span>}
              <ConfidencePill level={response.sourceConfidence} />
            </span>
          }
        />
        {response.latencyMs != null && <Row label="Latence totale" value={`${response.latencyMs} ms`} />}
        {response.headers && (
          <div className="inv-block-gap">
            <div className="inv-sublabel">En-têtes de réponse</div>
            <MonoBlock>
              {Object.entries(response.headers).map(([k, v]) => (
                <div key={k}><span className="inv-mono-key">{k}</span>: {v}</div>
              ))}
            </MonoBlock>
          </div>
        )}
        {response.bodyExcerpt && (
          <div className="inv-block-gap">
            <div className="inv-sublabel">Corps (extrait)</div>
            <MonoBlock>{response.bodyExcerpt}</MonoBlock>
          </div>
        )}
        {response.source === 'unknown' && (
          <div className="inv-note">
            Un code HTTP 403 ne prouve pas que le WAF a bloqué. Un signal explicite est requis.
          </div>
        )}
      </PanelSection>
    </div>
  )
}

/** Panneau ModSecurity — décision WAF, motif, score, règles */
function WafPanel({ data }: { data: JourneyData }) {
  const { waf } = data

  return (
    <div className="inv-panel">
      <PanelSection title={`${waf.engine}${waf.version ? ` v${waf.version}` : ''} — Décision`}>
        {/* Décision en avant */}
        <div className="inv-decision" data-state={waf.decision}>
          <div className="inv-decision-header">
            <span className="inv-decision-label">{STATE_LABELS[waf.decision]}</span>
            <ConfidencePill level={waf.decisionConfidence} />
          </div>
          {waf.decisionReason && (
            <div className="inv-decision-reason">{waf.decisionReason}</div>
          )}
        </div>

        {waf.anomalyScore != null && (
          <Row
            label="Score d'anomalie"
            value={
              <span>
                <strong className="inv-score-state" data-state={waf.decision}>{waf.anomalyScore}</strong>
                {waf.anomalyThreshold != null && (
                  <span className="inv-score-muted"> / seuil {waf.anomalyThreshold}</span>
                )}
              </span>
            }
          />
        )}
        {waf.processingTimeMs != null && <Row label="Temps traitement" value={`${waf.processingTimeMs} ms`} />}
      </PanelSection>

      <PanelSection title="Règles déclenchées">
        {waf.rulesTriggered.length > 0 ? (
          waf.rulesTriggered.map(rule => <RuleRow key={rule.id} rule={rule} />)
        ) : (
          <div className="inv-rule-meta-empty">
            {waf.decision === 'unknown' ? 'Déclenchement des règles inconnu.' : 'Aucune règle relevée dans cette simulation.'}
          </div>
        )}
      </PanelSection>
    </div>
  )
}

/** Panneau Target App — réception en premier, URL, source d'observation */
function CiblePanel({ data }: { data: JourneyData }) {
  const { target, waf } = data
  const receptionUnknown = target.reached == null
  const receptionReceived = target.reached === true
  const reachedAttr = receptionUnknown ? 'null' : String(receptionReceived)
  const receptionLabel = receptionUnknown ? 'Réception inconnue' : receptionReceived ? 'Atteinte' : 'Non atteinte'

  return (
    <div className="inv-panel">
      <PanelSection title="Target App — Réception">
        {/* Réception en avant */}
        <div className="inv-decision" data-reached={reachedAttr}>
          <div className="inv-decision-header">
            <span className="inv-decision-label">{receptionLabel}</span>
            <ConfidencePill level={target.reachedConfidence} />
          </div>
          {receptionUnknown && (
            <div className="inv-note">
              L'absence de trace ne suffit pas à conclure que la cible n'a rien reçu.
            </div>
          )}
        </div>

        <Row label="URL" value={target.url} />
        {target.processingTimeMs != null && <Row label="Temps traitement" value={`${target.processingTimeMs} ms`} />}
      </PanelSection>

      <PanelSection title="Sources de télémétrie">
        <Row label="Décision WAF" value={<ConfidencePill level={waf.decisionConfidence} />} />
        <Row label="Réception target" value={<ConfidencePill level={target.reachedConfidence} />} />
        <div className="inv-note">
          <span className="inv-note-label">Confirmé</span> : signal WAF explicite
          (log, en-tête, réponse signée). <span className="inv-note-label">Inféré</span> :
          déduit d'indices concordants. Un statut HTTP seul ne suffit pas.
        </div>
      </PanelSection>
    </div>
  )
}

// ─── Types Playground ─────────────────────────────────────────────────────────

interface ShotListItem {
  run_id: string
  status: string
  created_at: string
  method: string
  path: string
  waf_decision: string | null
  waf_score?: number | null
  tag?: string | null
  bookmarked?: boolean
  target_name?: string | null
}

interface ShotListResponse {
  items: ShotListItem[]
  total: number
  query_applied?: boolean
}

interface ScenarioResultDetail {
  id: string
  scenario_id: string
  execution_id: string
  waf_decision_observed: string | null
  target_behavior_observed: { http_status?: number; latency_ms?: number; body_hash?: string; redirect_location?: string } | null
  baseline_comparison: { http_status?: number; latency_ms?: number; body_hash?: string; redirect_location?: string } | null
  observation_provenance: string | null
  sequence_number: number | null
  recorded_at: string
}

interface WafEventOut {
  id: string
  event_type: string
  detection_status: string | null
  action: string | null
  provenance: string | null
  rule_id_normalized: string | null
  severity_normalized: string | null
  waf_mode: string | null
  normalized_at: string
}

interface ShotDetail {
  run_id: string
  status: string
  created_at: string
  completed_at: string | null
  method: string
  path: string
  headers: Record<string, string> | null
  body: string | null
  results: ScenarioResultDetail[]
  waf_events: WafEventOut[]
  waf_verdict: string | null
  waf_score: number | null
  target_id?: string
  target_name?: string
}

// ─── Helpers Playground ───────────────────────────────────────────────────────


const PROVENANCE_STYLES: Record<string, { label: string; className: string }> = {
  OBSERVED:  { label: 'OBSERVED',  className: 'bg-purple-900/40 text-purple-300' },
  INFERRED:  { label: 'INFERRED',  className: 'bg-amber-900/40 text-amber-300' },
  SIMULATED: { label: 'SIMULATED', className: 'bg-blue-900/40 text-blue-300' },
  UNKNOWN:   { label: 'UNKNOWN',   className: 'bg-zinc-800 text-zinc-400' },
}

function ProvenanceBadge({ provenance }: { provenance: string | null | undefined }) {
  const p = provenance?.toUpperCase() ?? 'UNKNOWN'
  const s = PROVENANCE_STYLES[p] ?? PROVENANCE_STYLES.UNKNOWN
  return (
    <span className={`inline-block font-mono text-[10px] px-1.5 py-0.5 rounded ${s.className}`}>
      {s.label}
    </span>
  )
}

// ─── Types PL Compare ─────────────────────────────────────────────────────────

interface PlCompareLine {
  pl: number
  verdict: string | null
  score: number | null
  rules: string[]
  status: string
}

interface PlCompareResult {
  pl_compare_id: string
  status: string
  lines: PlCompareLine[]
}

// ─── Persistence Playground ───────────────────────────────────────────────────

const PG_TARGET_KEY = 'waf_pg_target'
const PG_RECENT_PATHS_KEY = 'waf_pg_recent_paths'
const MAX_RECENT_PATHS = 10


function getRecentPaths(targetId: string): string[] {
  try {
    const stored = sessionStorage.getItem(PG_RECENT_PATHS_KEY)
    if (!stored) return []
    return (JSON.parse(stored) as Record<string, string[]>)[targetId] ?? []
  } catch { return [] }
}

function addRecentPath(targetId: string, path: string): void {
  try {
    const stored = sessionStorage.getItem(PG_RECENT_PATHS_KEY)
    const all: Record<string, string[]> = stored ? JSON.parse(stored) : {}
    const prev = all[targetId] ?? []
    all[targetId] = [path, ...prev.filter(p => p !== path)].slice(0, MAX_RECENT_PATHS)
    sessionStorage.setItem(PG_RECENT_PATHS_KEY, JSON.stringify(all))
  } catch { /* ignore */ }
}

// ─── PlaygroundTab ────────────────────────────────────────────────────────────

interface LastObservation {
  ts: string
  run_status: string
  observation_provenance: string | null
  http_status: number | null
  attribution: 'waf' | 'target' | 'unknown' | null
}

interface TargetInfo {
  id: string
  name: string
  default_path: string
  enabled: boolean
  activated: boolean
  last_observation: LastObservation | null
}

interface TargetListResponse { targets: TargetInfo[] }

interface TargetCheckResult {
  target_id: string
  checked_at: string
  waf_reachable: boolean
  target_inferred: boolean | null
  basis: string
  waf_http_status: number | null
}

interface PlaygroundTabProps {
  encoderPrefill?: { body?: string; path?: string } | null
  onEncoderPrefillConsumed?: () => void
  onLibraryPayload?: (payload: PayloadItem) => void
  fuzzerOpen?: boolean
}

function PlaygroundTab({ encoderPrefill, onEncoderPrefillConsumed, onLibraryPayload, fuzzerOpen }: PlaygroundTabProps) {
  const { t } = useTranslation('ui')

  // Targets disponibles
  const [availableTargets, setAvailableTargets] = useState<TargetInfo[]>([])
  const [targetsError, setTargetsError] = useState<string | null>(null)
  const [targetId, setTargetId] = useState<string>(() => {
    try { return sessionStorage.getItem(PG_TARGET_KEY) ?? 'default' } catch { return 'default' }
  })

  // Probe on-demand
  const probeIdRef = useRef<string | null>(null)
  const [checkResult, setCheckResult] = useState<TargetCheckResult | null>(null)
  const [checkLoading, setCheckLoading] = useState(false)
  const [checkError, setCheckError] = useState<string | null>(null)

  // Composeur
  const [method, setMethod] = useState('GET')
  const [path, setPath] = useState<string>(() => {
    try { return sessionStorage.getItem(`waf_pg_path_${sessionStorage.getItem(PG_TARGET_KEY) ?? 'default'}`) ?? '' } catch { return '' }
  })
  const [headerPairs, setHeaderPairs] = useState<{ key: string; value: string }[]>([])
  const [body, setBody] = useState('')

  // Shot en cours
  const [sending, setSending] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const [pollingRunId, setPollingRunId] = useState<string | null>(null)
  const [pollingStatus, setPollingStatus] = useState<string | null>(null)
  const [result, setResult] = useState<ShotDetail | null>(null)
  const [sendError, setSendError] = useState<string | null>(null)

  // Historique
  const [history, setHistory] = useState<ShotListItem[]>([])
  const [historyLoading, setHistoryLoading] = useState(false)

  // Comparaison shots
  const [compareIds, setCompareIds] = useState<[string | null, string | null]>([null, null])
  const [compareData, setCompareData] = useState<[ShotDetail | null, ShotDetail | null]>([null, null])
  const [compareLoading, setCompareLoading] = useState(false)

  // Suppression
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)

  // PL compare
  const [plCompareId, setPlCompareId] = useState<string | null>(null)
  const [plCompareResult, setPlCompareResult] = useState<PlCompareResult | null>(null)
  const [plComparing, setPlComparing] = useState(false)
  const plPollingRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Librairie payloads
  const [libraryOpen, setLibraryOpen] = useState(false)
  const [libraryWidth, setLibraryWidth] = useState(320)

  // Match & Replace
  const { rules: mrRules, updateRules: updateMrRules } = useMatchReplace()

  // HTTPQL
  const [httpqlQuery, setHttpqlQuery] = useState('')
  const [httpqlError, setHttpqlError] = useState<string | null>(null)

  // Annotations (cache optimiste)
  const [annotationsCache, setAnnotationsCache] = useState<Record<string, { tag?: string | null; bookmarked?: boolean; note?: string | null }>>({})

  // Chemins récents par cible (alimenté après chaque envoi)
  const [recentPaths, setRecentPaths] = useState<string[]>([])

  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Persistence sessionStorage — cible et chemin
  useEffect(() => {
    try { sessionStorage.setItem(PG_TARGET_KEY, targetId) } catch { /* ignore */ }
    setRecentPaths(getRecentPaths(targetId))
  }, [targetId])

  useEffect(() => {
    try { sessionStorage.setItem(`waf_pg_path_${targetId}`, path) } catch { /* ignore */ }
  }, [path, targetId])

  const hasBodyField = ['POST', 'PUT', 'PATCH'].includes(method)
  const canSend = path.trim().length > 0 && !sending

  // Applique le prefill encodeur
  useEffect(() => {
    if (!encoderPrefill) return
    if (encoderPrefill.body !== undefined) setBody(encoderPrefill.body)
    if (encoderPrefill.path !== undefined) setPath(encoderPrefill.path)
    onEncoderPrefillConsumed?.()
  }, [encoderPrefill]) // eslint-disable-line react-hooks/exhaustive-deps

  // Polling PL compare
  useEffect(() => {
    if (!plCompareId) return
    plPollingRef.current = setInterval(async () => {
      try {
        const result = await apiFetch<PlCompareResult>(`/api/playground/pl-compare/${plCompareId}`)
        setPlCompareResult(result)
        if (result.status === 'COMPLETED') {
          if (plPollingRef.current) clearInterval(plPollingRef.current)
          plPollingRef.current = null
          setPlComparing(false)
        }
      } catch { /* ignore */ }
    }, 2000)
    return () => {
      if (plPollingRef.current) {
        clearInterval(plPollingRef.current)
        plPollingRef.current = null
      }
    }
  }, [plCompareId])

  function handleTargetChange(newTargetId: string) {
    setTargetId(newTargetId)
    setCheckResult(null); setCheckError(null)
    const target = availableTargets.find(t => t.id === newTargetId)
    setPath(target?.default_path ?? '/')
    if (target?.activated) checkTargetAvailability(newTargetId)
  }

  const loadHistory = useCallback(async (q?: string) => {
    if (IS_SIMULATED) return
    setHistoryLoading(true)
    setHttpqlError(null)
    try {
      const url = '/api/playground/shots?limit=20' + (q && q.trim() ? `&q=${encodeURIComponent(q)}` : '')
      const data = await apiFetch<ShotListResponse>(url)
      setHistory(data.items)
    } catch (e) {
      if (e instanceof Error && e.message.includes('400')) {
        setHttpqlError(t('httpql.error_invalid') ?? 'Syntaxe HTTPQL invalide')
      }
      // autres erreurs transitoires ignorées
    } finally {
      setHistoryLoading(false)
    }
  }, [t]) // eslint-disable-line react-hooks/exhaustive-deps

  async function checkTargetAvailability(id: string) {
    if (IS_SIMULATED) return
    const myId = crypto.randomUUID()
    probeIdRef.current = myId
    setCheckLoading(true); setCheckResult(null); setCheckError(null)
    try {
      const r = await apiFetch<TargetCheckResult>(`/api/playground/targets/${id}/check`)
      if (probeIdRef.current === myId) setCheckResult(r)
    } catch (err) {
      if (probeIdRef.current === myId)
        setCheckError(err instanceof Error ? err.message : 'Erreur inconnue')
    } finally {
      if (probeIdRef.current === myId) setCheckLoading(false)
    }
  }

  // Chargement des targets disponibles au montage
  useEffect(() => {
    if (IS_SIMULATED) return
    apiFetch<TargetListResponse>('/api/playground/targets').then(data => {
      setAvailableTargets(data.targets)
      // Initialise le path depuis default_path si rien n'est stocké pour cette target
      if (!path) {
        const target = data.targets.find(t => t.id === targetId)
        if (target) setPath(target.default_path)
      }
      // Probe initiale si la target est activée
      const current = data.targets.find(t => t.id === targetId)
      if (current?.activated) checkTargetAvailability(targetId)
    }).catch(err => {
      setTargetsError(err instanceof Error ? err.message : 'Erreur inconnue')
    })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadHistory()
  }, [loadHistory])

  // Statuts terminaux reconnus
  const TERMINAL_STATUSES = new Set(['COMPLETED', 'FAILED', 'INTERRUPTED', 'CANCELLED'])
  // Messages par statut pendant le polling
  const RUN_STATUS_HINTS: Record<string, string> = {
    PENDING:       'En attente de mise en file…',
    ADAPTER_READY: 'Dans la file — le Runner va prendre ce shot…',
    RUNNING:       'Exécution en cours (WAF + baseline)…',
  }

  /**
   * Demande l'annulation du shot auprès du backend et met à jour l'UI.
   *
   * Atomicité : l'UI n'affiche "annulé" qu'après confirmation 200 du backend.
   * - 200 → polling arrêté, shot marqué annulé dans l'UI.
   * - 409 (RUNNING) → cancel impossible, hint affiché, polling continue.
   * - 409 (terminal) → shot déjà fini, polling arrêté, résultat rechargé.
   */
  async function handleCancelShot() {
    const capturedRunId = pollingRunId
    if (!capturedRunId) return
    setCancelling(true)
    try {
      await apiFetch(`/api/playground/shots/${capturedRunId}/cancel`, { method: 'POST' })
      // 200 : backend a confirmé CANCELLED
      if (pollingRef.current) { clearInterval(pollingRef.current); pollingRef.current = null }
      setPollingRunId(null)
      setSending(false)
      setCancelling(false)
      setPollingStatus(null)
      setSendError(t('playground.shot_cancelled'))
      loadHistory()
    } catch (err) {
      setCancelling(false)
      if (err instanceof ApiResponseError && err.status === 409) {
        // RUNNING : impossible d'annuler, le délai d'exécution (90 s) finalisera le shot.
        // Terminal : race condition (shot fini pendant le cancel), on recharge l'état.
        try {
          const shot = await apiFetch<ShotDetail>(`/api/playground/shots/${capturedRunId}`)
          setPollingStatus(shot.status)
          if (TERMINAL_STATUSES.has(shot.status)) {
            if (pollingRef.current) { clearInterval(pollingRef.current); pollingRef.current = null }
            setPollingRunId(null)
            setResult(shot)
            setSending(false)
            setPollingStatus(null)
            loadHistory()
          } else {
            // RUNNING : polling continue, on informe
            setSendError(t('playground.cancel_running_hint'))
            setTimeout(() => setSendError(null), 4000)
          }
        } catch { /* réseau transitoire */ }
      }
      // Autre erreur réseau : on continue de poller
    }
  }

  /**
   * Utilisé uniquement sur dépassement du délai d'affichage (150 s).
   * Tente un cancel côté backend (shots ADAPTER_READY), puis arrête l'UI.
   * Pour les shots RUNNING, le délai d'exécution backend (heartbeat expiry 90 s) prend le relais.
   */
  async function abortOnDeadline(runId: string, reason: string) {
    if (pollingRef.current) { clearInterval(pollingRef.current); pollingRef.current = null }
    try {
      await apiFetch(`/api/playground/shots/${runId}/cancel`, { method: 'POST' })
    } catch { /* 409 RUNNING ou terminal : backend gère */ }
    setPollingRunId(null)
    setSending(false)
    setCancelling(false)
    setPollingStatus(null)
    setSendError(reason)
  }

  // Polling — arrêt sur statut terminal ou dépassement du délai d'affichage (150 s).
  //
  // Distinctions de délais :
  // - Délai de prise en charge (pickup) : ADAPTER_READY → RUNNING (runner disponible → quasi-immédiat)
  // - Timeout HTTP (exécution) : JOB_TIMEOUT=15 s dans le runner (WAF/target timeout)
  // - Expiration heartbeat : 90 s backend (runner disparu → INTERRUPTED)
  // - Délai d'affichage : 150 s = plafond UI (> 90 s pour capturer INTERRUPTED ; cancel button évite l'attente)
  useEffect(() => {
    if (!pollingRunId) return
    const capturedRunId = pollingRunId
    const deadline = Date.now() + 150_000
    pollingRef.current = setInterval(async () => {
      if (Date.now() > deadline) {
        const hint = pollingStatus === 'ADAPTER_READY'
          ? 'Le service de test ne répond pas — le lab est peut-être en cours de démarrage. Réessayez dans quelques instants.'
          : pollingStatus === 'RUNNING'
            ? 'Le test dure plus longtemps que prévu. Réessayez dans quelques instants.'
            : 'Aucun résultat reçu. Réessayez dans quelques instants.'
        // abortOnDeadline tente un cancel backend (couvre shots ADAPTER_READY abandonnés)
        abortOnDeadline(
          capturedRunId,
          hint,
        )
        return
      }
      try {
        const shot = await apiFetch<ShotDetail>(`/api/playground/shots/${capturedRunId}`)
        setPollingStatus(shot.status)
        if (TERMINAL_STATUSES.has(shot.status)) {
          if (pollingRef.current) clearInterval(pollingRef.current)
          pollingRef.current = null
          setPollingRunId(null)
          setResult(shot)
          setSending(false)
          setPollingStatus(null)
          if (shot.status !== 'COMPLETED') {
            setSendError(
              shot.status === 'FAILED'
                ? 'Aucune réponse complète reçue (délai dépassé ou erreur réseau). Réessayez.'
                : shot.status === 'INTERRUPTED'
                  ? 'Le test a été interrompu par une opération de maintenance. Réessayez dans quelques instants.'
                  : shot.status === 'CANCELLED'
                    ? t('playground.shot_cancelled')
                    : `Statut inattendu : ${shot.status.toLowerCase()}.`,
            )
          }
          loadHistory()
        }
      } catch {
        // Erreur réseau transitoire — le polling continue
      }
    }, 2000)
    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current)
        pollingRef.current = null
      }
    }
  }, [pollingRunId, loadHistory])  // eslint-disable-line react-hooks/exhaustive-deps

  // Refetch différé si shot COMPLETED sans events natifs (collecteur asynchrone)
  useEffect(() => {
    if (!result || result.status !== 'COMPLETED' || result.waf_events.length > 0) return
    const timer = setTimeout(async () => {
      try {
        const updated = await apiFetch<ShotDetail>(`/api/playground/shots/${result.run_id}`)
        if (updated.waf_events.length > 0) setResult(updated)
      } catch { /* ignore */ }
    }, 6000)
    return () => clearTimeout(timer)
  }, [result])

  async function sendShot(opts: { method: string; path: string; headers: Record<string, string> | null; body: string | null; target_id?: string }) {
    setSending(true)
    setSendError(null)
    setResult(null)
    try {
      const { run_id } = await apiFetch<{ run_id: string }>('/api/playground/shots', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...opts, target_id: opts.target_id ?? targetId }),
      })
      setPollingRunId(run_id)
      const usedTarget = opts.target_id ?? targetId
      addRecentPath(usedTarget, opts.path)
      setRecentPaths(getRecentPaths(usedTarget))
    } catch (e) {
      setSendError(e instanceof Error ? e.message : 'Erreur inconnue')
      setSending(false)
    }
  }

  async function handleSend() {
    if (!canSend) return
    const headerObj: Record<string, string> = {}
    for (const h of headerPairs) {
      if (h.key.trim()) headerObj[h.key.trim()] = h.value
    }
    const transformedPath = applyRules(path.trim(), mrRules, 'path')
    const transformedBody = hasBodyField && body.trim() ? applyRules(body, mrRules, 'body') : null

    if (!transformedPath) {
      setSendError(t('match_replace.empty_path_error'))
      return
    }

    await sendShot({
      method,
      path: transformedPath,
      headers: Object.keys(headerObj).length > 0 ? headerObj : null,
      body: transformedBody,
      target_id: targetId,
    })
  }

  async function handleReplayShot(shot: ShotListItem) {
    if (IS_SIMULATED) return
    try {
      const detail = await apiFetch<ShotDetail>(`/api/playground/shots/${shot.run_id}`)
      setMethod(detail.method)
      setPath(detail.path)
      setHeaderPairs(
        detail.headers
          ? Object.entries(detail.headers).map(([k, v]) => ({ key: k, value: v }))
          : [],
      )
      setBody(detail.body ?? '')
      await sendShot({
        method: detail.method,
        path: detail.path,
        headers: detail.headers,
        body: detail.body,
      })
    } catch (e) {
      setSendError(e instanceof Error ? e.message : 'Erreur lors du rechargement')
    }
  }

  async function handleDelete(runId: string) {
    if (IS_SIMULATED) return
    try {
      await apiFetch(`/api/playground/shots/${runId}`, { method: 'DELETE' })
      setConfirmDeleteId(null)
      setHistory(h => h.filter(s => s.run_id !== runId))
      if (result?.run_id === runId) setResult(null)
      // Retire des sélections comparaison
      setCompareIds(([a, b]) => [a === runId ? null : a, b === runId ? null : b])
      setCompareData(([a, b]) => [
        a?.run_id === runId ? null : a,
        b?.run_id === runId ? null : b,
      ])
    } catch (e) {
      setSendError(e instanceof Error ? e.message : 'Erreur lors de la suppression')
    }
  }

  async function handleAnnotation(runId: string, update: { tag?: string | null; bookmarked?: boolean; note?: string | null }) {
    // Mise à jour optimiste
    setAnnotationsCache(prev => ({
      ...prev,
      [runId]: { ...(prev[runId] ?? {}), ...update },
    }))
    try {
      await apiFetch(`/api/playground/shots/${runId}/annotation`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(update),
      })
    } catch {
      // Rollback
      setAnnotationsCache(prev => {
        const next = { ...prev }
        delete next[runId]
        return next
      })
    }
  }

  function toggleCompareId(runId: string) {
    setCompareIds(([a, b]) => {
      if (a === runId) return [null, b]
      if (b === runId) return [a, null]
      if (a === null) return [runId, b]
      if (b === null) return [a, runId]
      return [runId, b]  // remplace le premier
    })
    setCompareData([null, null])
  }

  async function handleCompare() {
    const [idA, idB] = compareIds
    if (!idA || !idB) return
    setCompareLoading(true)
    try {
      const [detailA, detailB] = await Promise.all([
        apiFetch<ShotDetail>(`/api/playground/shots/${idA}`),
        apiFetch<ShotDetail>(`/api/playground/shots/${idB}`),
      ])
      setCompareData([detailA, detailB])
    } catch {
      // ignore
    } finally {
      setCompareLoading(false)
    }
  }

  // Rendu des panneaux résultat
  function renderResultPanels(detail: ShotDetail) {
    const r = detail.results[0]
    if (!r) {
      return (
        <p className="text-xs text-[var(--color-text-secondary)] italic">
          {detail.status === 'FAILED'
          ? 'Aucun résultat disponible (erreur réseau ou délai dépassé). Réessayez.'
          : detail.status === 'INTERRUPTED'
            ? 'Test interrompu avant d\'obtenir un résultat. Envoyez à nouveau la requête.'
            : 'Aucun résultat disponible.'}
        </p>
      )
    }

    // Erreur de connexion : container non démarré
    if (r.observation_provenance === 'connection-error') {
      const tb = (r.target_behavior_observed ?? {}) as Record<string, string>
      const failedUrl = tb.failed_url ?? ''
      const targetId = tb.target_id || detail.target_id || ''
      // Extraire le hostname depuis l'URL pour nommer le container (ex: "juice-shop-baseline")
      let failedHost = failedUrl
      try { failedHost = new URL(failedUrl).hostname } catch { /* ignore */ }
      const remedy = targetId && targetId !== 'default'
        ? `bash /home/waf-user/start-v1.sh --targets ${targetId}`
        : 'bash /home/waf-user/start-v1.sh'
      return (
        <div className="space-y-3 rounded-lg border border-[var(--color-sev-high)] bg-[var(--color-bg-elevated)] p-4">
          <div className="text-sm font-semibold text-[var(--color-sev-high)]">Container inaccessible</div>
          {failedHost && (
            <p className="text-xs text-[var(--color-text-secondary)]">
              Le container <code className="font-mono text-[var(--color-text-primary)]">{failedHost}</code> n'a pas répondu.
            </p>
          )}
          <p className="text-xs text-[var(--color-text-secondary)]">
            Exécutez sur la VM :
          </p>
          <code className="block rounded bg-[var(--color-bg-base)] px-3 py-2 text-xs font-mono text-[var(--color-text-primary)] select-all">
            {remedy}
          </code>
        </div>
      )
    }
    const wafStatus = r.target_behavior_observed?.http_status
    const wafLatency = r.target_behavior_observed?.latency_ms
    const baseStatus = r.baseline_comparison?.http_status
    const baseLatency = r.baseline_comparison?.latency_ms

    // HTTP 502 sur Path A avec une target non-default = container de la cible non démarré
    const shotTargetId = detail.target_id ?? ''
    const shotTargetName = detail.target_name ?? shotTargetId
    if (wafStatus === 502 && shotTargetId && shotTargetId !== 'default') {
      const remedy = `./start-v1.sh --targets ${shotTargetId}`
      return (
        <div className="space-y-3 rounded-lg border border-[var(--color-sev-high)] bg-[var(--color-bg-elevated)] p-4">
          <div className="text-sm font-semibold text-[var(--color-sev-high)]">Cible non démarrée</div>
          <p className="text-xs text-[var(--color-text-secondary)]">
            Le WAF retourne HTTP 502 : le container de la cible{' '}
            <code className="font-mono text-[var(--color-text-primary)]">{shotTargetName}</code>{' '}
            n'est pas accessible. Cette cible nécessite des containers supplémentaires.
          </p>
          <p className="text-xs text-[var(--color-text-secondary)]">Exécutez sur la VM :</p>
          <code className="block rounded bg-[var(--color-bg-base)] px-3 py-2 text-xs font-mono text-[var(--color-text-primary)] select-all">
            {remedy}
          </code>
        </div>
      )
    }

    const hasNative = detail.waf_verdict !== null
    const displayVerdict = hasNative ? detail.waf_verdict : r.waf_decision_observed

    return (
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          {/* Chemin A — WAF */}
          <div className="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3 space-y-2">
            <div className="text-xs font-semibold text-[var(--color-text-secondary)] mb-1">{t('playground.path_a_label')}</div>
            <div className="flex items-center gap-2">
              <VerdictBadge verdict={displayVerdict} />
              <span className="text-xs text-[var(--color-text-secondary)]">
                {hasNative ? 'audit log WAF' : 'inféré HTTP'}
              </span>
            </div>
            {wafStatus != null && (
              <div className="text-xs text-[var(--color-text-secondary)]">
                HTTP <span className="font-mono text-[var(--color-text-primary)]">{wafStatus}</span>
                {wafLatency != null && <span className="ml-2">{wafLatency} ms</span>}
              </div>
            )}
            {r.target_behavior_observed?.redirect_location && (
              <div className="text-xs text-[var(--color-text-secondary)] truncate" title={r.target_behavior_observed.redirect_location}>
                {t('playground.redirect_location')}: <span className="font-mono text-[var(--color-text-primary)]">{r.target_behavior_observed.redirect_location}</span>
              </div>
            )}
          </div>
          {/* Chemin C — Baseline */}
          <div className="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3 space-y-2">
            <div className="text-xs font-semibold text-[var(--color-text-secondary)] mb-1">{t('playground.path_c_label')}</div>
            <div className="text-xs text-[var(--color-text-secondary)]">
              HTTP <span className="font-mono text-[var(--color-text-primary)]">{baseStatus ?? '—'}</span>
              {baseLatency != null && <span className="ml-2">{baseLatency} ms</span>}
            </div>
            {r.baseline_comparison?.redirect_location && (
              <div className="text-xs text-[var(--color-text-secondary)] truncate" title={r.baseline_comparison.redirect_location}>
                {t('playground.redirect_location')}: <span className="font-mono text-[var(--color-text-primary)]">{r.baseline_comparison.redirect_location}</span>
              </div>
            )}
            {r.baseline_comparison?.body_hash && (
              <div className="text-xs text-[var(--color-text-secondary)] font-mono truncate" title={r.baseline_comparison.body_hash}>
                sha256: {r.baseline_comparison.body_hash.slice(0, 12)}…
              </div>
            )}
          </div>
        </div>
        {/* Règles WAF déclenchées (audit log natif) */}
        {detail.waf_events.length > 0 && (
          <div className="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3">
            <div className="text-xs font-semibold text-[var(--color-text-secondary)] mb-2">{t('playground.waf_rules_label')}</div>
            <table className="w-full text-xs">
              <thead>
                <tr className="text-[var(--color-text-secondary)]">
                  <th className="text-left pb-1 pr-3">{t('playground.rule_id_label')}</th>
                  <th className="text-left pb-1 pr-3">{t('playground.rule_severity_label')}</th>
                  <th className="text-left pb-1 pr-3">{t('playground.rule_type_label')}</th>
                  <th className="text-left pb-1">{t('playground.rule_provenance_label')}</th>
                </tr>
              </thead>
              <tbody>
                {detail.waf_events.map(ev => (
                  <tr key={ev.id} className="border-t border-[var(--color-border)]">
                    <td className="py-1 pr-3 font-mono text-[var(--color-text-primary)]">{ev.rule_id_normalized ?? '—'}</td>
                    <td className="py-1 pr-3 text-[var(--color-text-secondary)]">{ev.severity_normalized ?? '—'}</td>
                    <td className="py-1 pr-3 text-[var(--color-text-secondary)]">{ev.event_type}</td>
                    <td className="py-1">
                      <ProvenanceBadge provenance={ev.provenance} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {detail.waf_score !== null && (
              <div className="mt-2 pt-2 border-t border-[var(--color-border)] flex items-center gap-2 text-xs text-[var(--color-text-secondary)]">
                <span>{t('playground.waf_score_label')} :</span>
                <span className="font-mono text-[var(--color-text-primary)]">{detail.waf_score}</span>
                <ProvenanceBadge provenance="OBSERVED" />
              </div>
            )}
          </div>
        )}
      </div>
    )
  }

  async function handlePlCompare() {
    setPlComparing(true)
    setPlCompareResult(null)
    setPlCompareId(null)
    const headerObj: Record<string, string> = {}
    for (const h of headerPairs) {
      if (h.key.trim()) headerObj[h.key.trim()] = h.value
    }
    try {
      const { pl_compare_id } = await apiFetch<{ pl_compare_id: string }>('/api/playground/pl-compare', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          method,
          path: path.trim(),
          headers: Object.keys(headerObj).length > 0 ? headerObj : null,
          body: hasBodyField && body.trim() ? body : null,
        }),
      })
      setPlCompareId(pl_compare_id)
    } catch (e) {
      setSendError(e instanceof Error ? e.message : 'Erreur PL compare')
      setPlComparing(false)
    }
  }

  function handleLibrarySendToPlayground(payload: PayloadItem) {
    // path si commence par /, sinon body
    if (payload.value.startsWith('/')) {
      setPath(payload.value)
      setMethod('GET')
    } else {
      setBody(payload.value)
      if (!['POST', 'PUT', 'PATCH'].includes(method)) setMethod('POST')
    }
    setLibraryOpen(false)
    onLibraryPayload?.(payload)
  }

  function handleLibrarySendToFuzzer(payload: PayloadItem) {
    setLibraryOpen(false)
    onLibraryPayload?.(payload)
  }

  function handleResizeMouseDown(e: React.MouseEvent) {
    const startX = e.clientX
    const startWidth = libraryWidth
    e.preventDefault()
    document.body.classList.add('inv-resizing')

    function onMouseMove(ev: MouseEvent) {
      const delta = startX - ev.clientX
      setLibraryWidth(Math.max(200, Math.min(600, startWidth + delta)))
    }

    function onMouseUp() {
      document.body.classList.remove('inv-resizing')
      document.removeEventListener('mousemove', onMouseMove)
      document.removeEventListener('mouseup', onMouseUp)
    }

    document.addEventListener('mousemove', onMouseMove)
    document.addEventListener('mouseup', onMouseUp)
  }

  if (IS_SIMULATED) {
    return (
      <div className="p-6 text-sm text-[var(--color-text-secondary)]">
        {t('playground.simulated_unavailable')}
      </div>
    )
  }

  const [compareA, compareB] = compareData
  const [selA, selB] = compareIds

  return (
    <div
      className="inv-playground-layout"
      data-library={libraryOpen ? 'open' : 'closed'}
      style={{ '--library-width': `${libraryWidth}px` } as React.CSSProperties}
    >
    <div className="inv-playground-main">
      {/* ── Config WAF (LOT-14) ────────────────────────────────────────── */}
      <WafConfigPanel shotInFlight={sending} onApplied={() => {
        // Rotation UUID : la probe in-flight (UUID périmé) sera ignorée quand elle termine.
        const activated = availableTargets.find(t => t.id === targetId)?.activated
        if (activated) checkTargetAvailability(targetId)
        else { setCheckResult(null); setCheckError(null) }
      }} />

      {/* ── Composeur ──────────────────────────────────────────────────── */}
      <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
        <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">{t('playground.composer_title')}</p>

        {/* Sélecteur de target (affiché seulement si > 1 target disponible) */}
        {availableTargets.length > 1 && (
          <div className="space-y-1" data-testid="target-check-area">
            <div className="flex items-center gap-2">
              <span className="text-xs text-[var(--color-text-secondary)] shrink-0">{t('playground.target_label')}</span>
              <select
                value={targetId}
                onChange={e => handleTargetChange(e.target.value)}
                className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1.5 text-sm text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)]"
                aria-label={t('playground.target_label')}
                data-testid="playground-target"
              >
                {availableTargets.map(tgt => (
                  <option key={tgt.id} value={tgt.id}>{tgt.name}</option>
                ))}
              </select>
            </div>
            {/* Probe on-demand */}
            {targetsError && (
              <p role="alert" className="text-xs text-red-500">{targetsError}</p>
            )}
            {checkLoading && (
              <p className="text-xs text-[var(--color-text-secondary)]">{t('playground.check_pending')}</p>
            )}
            {!checkLoading && checkError && (
              <p role="alert" className="text-xs text-red-500">{checkError}</p>
            )}
            {!checkLoading && !checkError && checkResult && (() => {
              const age = Math.round((Date.now() - new Date(checkResult.checked_at).getTime()) / 1000)
              const ageStr = age < 60 ? `${age}s` : `${Math.round(age / 60)}min`
              if (!checkResult.waf_reachable) {
                const key = checkResult.basis === 'waf_timeout' ? 'check_waf_timeout' : 'check_waf_unreachable'
                return <p className="text-xs text-orange-500">{t(`playground.${key}`, { age: ageStr })}</p>
              }
              if (checkResult.target_inferred === false) {
                return <p className="text-xs text-orange-500">{t('playground.check_target_unreachable', { status: checkResult.waf_http_status, age: ageStr })}</p>
              }
              if (checkResult.target_inferred === null) {
                return <p className="text-xs text-[var(--color-text-secondary)]">{t('playground.check_unknown', { basis: checkResult.basis, age: ageStr })}</p>
              }
              return <p className="text-xs text-green-600">{t('playground.check_ok', { age: ageStr })}</p>
            })()}
          </div>
        )}

        {/* Méthode + Chemin */}
        <div className="flex gap-2">
          <select
            value={method}
            onChange={e => setMethod(e.target.value)}
            className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1.5 text-sm text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] shrink-0"
            aria-label={t('playground.method_label')}
            data-testid="playground-method"
          >
            {['GET','POST','PUT','DELETE','PATCH'].map(m => <option key={m}>{m}</option>)}
          </select>
          <input
            type="text"
            value={path}
            onChange={e => setPath(e.target.value)}
            placeholder="/lab/sql?id=1"
            list="playground-recent-paths"
            className="flex-1 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] font-mono"
            aria-label={t('playground.path_label')}
            data-testid="playground-path"
          />
          {recentPaths.length > 0 && (
            <datalist id="playground-recent-paths">
              {recentPaths.map(p => <option key={p} value={p} />)}
            </datalist>
          )}
        </div>

        {/* En-têtes */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-xs text-[var(--color-text-secondary)]">{t('playground.headers_label')}</span>
            <button
              type="button"
              className="text-xs text-[var(--color-accent)] hover:underline"
              onClick={() => setHeaderPairs(h => [...h, { key: '', value: '' }])}
              data-testid="playground-add-header"
            >
              {t('playground.header_add')}
            </button>
          </div>
          {headerPairs.map((hp, i) => (
            <div key={i} className="flex gap-1.5 mb-1">
              <input
                type="text"
                placeholder={t('playground.header_key_placeholder')}
                value={hp.key}
                onChange={e => setHeaderPairs(ps => ps.map((p, j) => j === i ? { ...p, key: e.target.value } : p))}
                className="flex-1 rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs font-mono text-[var(--color-text-primary)] focus:outline-none"
              />
              <input
                type="text"
                placeholder={t('playground.header_value_placeholder')}
                value={hp.value}
                onChange={e => setHeaderPairs(ps => ps.map((p, j) => j === i ? { ...p, value: e.target.value } : p))}
                className="flex-1 rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs font-mono text-[var(--color-text-primary)] focus:outline-none"
              />
              <button
                type="button"
                className="text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)] text-xs px-1"
                onClick={() => setHeaderPairs(ps => ps.filter((_, j) => j !== i))}
                aria-label={t('playground.header_remove_label')}
              >
                ✕
              </button>
            </div>
          ))}
        </div>

        {/* Corps */}
        {hasBodyField && (
          <div>
            <label className="block text-xs text-[var(--color-text-secondary)] mb-1">{t('playground.body_label')}</label>
            <textarea
              value={body}
              onChange={e => setBody(e.target.value)}
              rows={4}
              className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs font-mono text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] resize-y"
              placeholder='{"key": "value"}'
              data-testid="playground-body"
            />
          </div>
        )}

        {/* Boutons Envoyer / Librairie / PL compare */}
        <div className="flex items-center gap-3 flex-wrap">
          <button
            type="button"
            onClick={handleSend}
            disabled={!canSend}
            className="rounded-md bg-[var(--color-action)] px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-40 disabled:cursor-not-allowed"
            data-testid="playground-send"
          >
            {sending ? t('playground.sending') : t('playground.send')}
          </button>
          <button
            type="button"
            onClick={() => setLibraryOpen(v => !v)}
            aria-pressed={libraryOpen}
            className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
            data-testid="playground-library-btn"
          >
            {libraryOpen ? t('library.close') : t('library.btn_open')}
          </button>
          <button
            type="button"
            onClick={handlePlCompare}
            disabled={!canSend || plComparing}
            className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)] disabled:opacity-40 disabled:cursor-not-allowed"
            data-testid="pl-compare-btn"
          >
            {plComparing ? t('plcompare.comparing') : t('plcompare.btn_compare')}
          </button>
          {sending && (
            <>
              <span className="text-xs text-[var(--color-text-secondary)] animate-pulse">
                {(pollingStatus != null && RUN_STATUS_HINTS[pollingStatus]) || t('playground.sending_hint')}
              </span>
              {pollingRunId && (
                <button
                  type="button"
                  onClick={handleCancelShot}
                  disabled={cancelling}
                  className="rounded-md border border-[var(--color-sev-high)] px-3 py-1.5 text-xs font-medium text-[var(--color-sev-high)] hover:bg-[var(--color-bg-elevated)] disabled:opacity-40 disabled:cursor-not-allowed"
                  data-testid="playground-cancel-shot"
                >
                  {cancelling ? '…' : t('playground.cancel_shot')}
                </button>
              )}
            </>
          )}
        </div>

        {sendError && (
          <p role="alert" className="text-xs text-[var(--color-sev-critical)]" data-testid="playground-error">
            {sendError}
          </p>
        )}

        {/* ── Match & Replace ────────────────────────────────────────── */}
        <MatchReplace rules={mrRules} onRulesChange={updateMrRules} />
      </div>

      {/* ── Résultat ──────────────────────────────────────────────────── */}
      {result && (
        <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">{t('playground.result_title')}</p>
            <span className={`text-xs rounded-full px-2 py-0.5 border ${result.status === 'COMPLETED' ? 'border-green-700/60 text-green-400' : 'border-red-700/60 text-red-400'}`}>
              {result.status}
            </span>
          </div>
          <div className="text-xs text-[var(--color-text-secondary)] font-mono">
            <span className="font-semibold">{result.method}</span> {result.path}
          </div>
          {renderResultPanels(result)}
        </div>
      )}

      {/* ── PL Compare ───────────────────────────────────────────────── */}
      {plCompareResult && (
        <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
              {t('plcompare.section_title')}
            </p>
            <span className="text-xs text-[var(--color-text-secondary)]">{plCompareResult.status}</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs" data-testid="pl-compare-table">
              <thead>
                <tr className="border-b border-[var(--color-border)]">
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('plcompare.col_pl')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('plcompare.col_verdict')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('plcompare.col_rules')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('plcompare.col_score')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {plCompareResult.lines.map((line, idx) => {
                  // Règles nouvelles = présentes à ce PL mais pas au PL précédent
                  const prevRules = idx > 0 ? new Set(plCompareResult.lines[idx - 1].rules) : new Set<string>()
                  return (
                    <tr key={line.pl}>
                      <td className="px-2 py-2 font-semibold text-[var(--color-text-primary)]">PL{line.pl}</td>
                      <td className="px-2 py-2">
                        <VerdictBadge verdict={line.verdict} />
                      </td>
                      <td className="px-2 py-2 font-mono">
                        {line.rules.length === 0
                          ? <span className="text-[var(--color-text-secondary)]">—</span>
                          : line.rules.map(r => (
                            <span
                              key={r}
                              className={`mr-1 ${!prevRules.has(r) && idx > 0 ? 'pl-rule-new text-yellow-400 font-semibold' : 'text-[var(--color-text-secondary)]'}`}
                              title={!prevRules.has(r) && idx > 0 ? t('plcompare.new_rule_hint') : undefined}
                            >
                              {r}
                            </span>
                          ))
                        }
                      </td>
                      <td className="px-2 py-2 text-[var(--color-text-secondary)]">
                        {line.score != null ? line.score : '—'}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ── Historique + Comparaison côte à côte ─────────────────────── */}
      <div className="flex gap-3 items-start">
      <div className="flex-1 min-w-0 rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
        <div className="flex items-center justify-between">
          <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
            {t('playground.history_title')} ({history.length} {t('playground.history_shot_unit')})
          </p>
          {(selA || selB) && (
            <div className="flex items-center gap-2">
              {selA && selB ? (
                <button
                  type="button"
                  onClick={handleCompare}
                  disabled={compareLoading}
                  className="rounded-md border border-[var(--color-accent)] px-3 py-1 text-xs font-medium text-[var(--color-accent)] hover:bg-[var(--color-bg-elevated)] disabled:opacity-40"
                  data-testid="playground-compare"
                >
                  {compareLoading ? '…' : t('playground.compare_btn')}
                </button>
              ) : (
                <span className="text-xs text-[var(--color-text-secondary)] italic">
                  {t('playground.compare_select_second')}
                </span>
              )}
              <button
                type="button"
                onClick={() => { setCompareIds([null, null]); setCompareData([null, null]) }}
                className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)]"
                title={t('playground.compare_cancel')}
              >
                ✕
              </button>
            </div>
          )}
        </div>

        {/* ── Barre HTTPQL ──────────────────────────────────────────────── */}
        <div className="flex gap-2">
          <input
            type="text"
            value={httpqlQuery}
            onChange={e => setHttpqlQuery(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter') loadHistory(httpqlQuery) }}
            placeholder={t('httpql.placeholder')}
            className="flex-1 rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-xs font-mono text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)]"
            aria-label={t('httpql.label')}
            data-testid="httpql-input"
          />
          <button
            type="button"
            onClick={() => loadHistory(httpqlQuery)}
            className="rounded border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
            data-testid="httpql-submit"
          >
            {t('httpql.submit')}
          </button>
          {httpqlQuery && (
            <button
              type="button"
              onClick={() => { setHttpqlQuery(''); loadHistory('') }}
              className="rounded border border-[var(--color-border)] px-2 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
              data-testid="httpql-clear"
            >
              ✕
            </button>
          )}
        </div>
        {httpqlError && (
          <p role="alert" className="text-xs text-[var(--color-sev-critical)]" data-testid="httpql-error">
            {httpqlError}
          </p>
        )}

        {historyLoading ? (
          <div className="h-8 animate-pulse rounded bg-[var(--color-bg-elevated)]" />
        ) : history.length === 0 ? (
          <p className="text-xs text-[var(--color-text-secondary)] italic">
            {t('playground.history_empty')}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[var(--color-border)]">
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)] whitespace-nowrap">{t('playground.col_date')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('playground.col_method')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('playground.col_path')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('playground.col_verdict')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('annotation.col_label') ?? ''}</th>
                  {availableTargets.length > 1 && (
                    <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('playground.col_target')}</th>
                  )}
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('playground.col_status')}</th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">{t('playground.col_actions')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {history.map(shot => {
                  const isSel = shot.run_id === selA || shot.run_id === selB
                  return (
                    <tr
                      key={shot.run_id}
                      className={isSel ? 'bg-[var(--color-accent)]/5' : ''}
                      data-testid={`shot-${shot.run_id}`}
                    >
                      <td className="px-2 py-2 text-[var(--color-text-secondary)] whitespace-nowrap">
                        {new Date(shot.created_at).toLocaleString()}
                      </td>
                      <td className="px-2 py-2 font-mono text-[var(--color-text-primary)]">{shot.method}</td>
                      <td className="px-2 py-2 font-mono text-[var(--color-text-primary)] max-w-[200px] truncate" title={shot.path}>
                        {shot.path}
                      </td>
                      <td className="px-2 py-2">
                        <VerdictBadge verdict={shot.waf_decision} />
                      </td>
                      <td className="px-2 py-2">
                        <div className="flex items-center gap-1">
                          {/* Pastille tag : cycle none→red→yellow→green→none */}
                          <button
                            type="button"
                            title={t('annotation.tag_title')}
                            onClick={() => {
                              const ann = annotationsCache[shot.run_id]
                              const cur = ann?.tag !== undefined ? ann.tag : shot.tag ?? null
                              const next = cur === null ? 'red' : cur === 'red' ? 'yellow' : cur === 'yellow' ? 'green' : null
                              handleAnnotation(shot.run_id, { tag: next })
                            }}
                            className="w-4 h-4 rounded-full border border-[var(--color-border)] shrink-0"
                            style={{
                              backgroundColor: TAG_COLORS[
                                (annotationsCache[shot.run_id]?.tag !== undefined
                                  ? annotationsCache[shot.run_id].tag
                                  : shot.tag) ?? ''
                              ] ?? 'transparent',
                            }}
                            data-testid={`tag-btn-${shot.run_id}`}
                            aria-label={t('annotation.tag_title')}
                          />
                          {/* Bookmark étoile */}
                          <button
                            type="button"
                            title={t('annotation.bookmark_title')}
                            onClick={() => {
                              const ann = annotationsCache[shot.run_id]
                              const cur = ann?.bookmarked !== undefined ? ann.bookmarked : shot.bookmarked ?? false
                              handleAnnotation(shot.run_id, { bookmarked: !cur })
                            }}
                            className="text-xs"
                            data-testid={`bookmark-btn-${shot.run_id}`}
                            aria-label={t('annotation.bookmark_title')}
                          >
                            {(() => {
                              const ann = annotationsCache[shot.run_id]
                              const bk = ann?.bookmarked !== undefined ? ann.bookmarked : shot.bookmarked ?? false
                              return bk ? '★' : '☆'
                            })()}
                          </button>
                        </div>
                      </td>
                      {availableTargets.length > 1 && (
                        <td className="px-2 py-2 text-xs text-[var(--color-text-secondary)]">
                          {shot.target_name ?? '—'}
                        </td>
                      )}
                      <td className="px-2 py-2 text-[var(--color-text-secondary)]">
                        {shot.status}
                      </td>
                      <td className="px-2 py-2">
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            className="text-xs text-[var(--color-accent)] hover:underline"
                            onClick={() => handleReplayShot(shot)}
                            disabled={sending}
                            data-testid={`replay-${shot.run_id}`}
                          >
                            {t('playground.action_replay')}
                          </button>
                          <span className="text-[var(--color-border)]">·</span>
                          <button
                            type="button"
                            className={`text-xs hover:underline ${isSel ? 'text-[var(--color-accent)] font-semibold' : 'text-[var(--color-text-secondary)]'}`}
                            onClick={() => toggleCompareId(shot.run_id)}
                            data-testid={`compare-select-${shot.run_id}`}
                          >
                            {isSel ? t('playground.action_compare_selected') : t('playground.action_compare')}
                          </button>
                          <span className="text-[var(--color-border)]">·</span>
                          {confirmDeleteId === shot.run_id ? (
                            <>
                              <button
                                type="button"
                                className="text-xs text-[var(--color-sev-critical)] hover:underline"
                                onClick={() => handleDelete(shot.run_id)}
                                data-testid={`confirm-delete-${shot.run_id}`}
                              >
                                {t('playground.action_delete_confirm')}
                              </button>
                              <button
                                type="button"
                                className="text-xs text-[var(--color-text-secondary)] hover:underline"
                                onClick={() => setConfirmDeleteId(null)}
                              >
                                {t('playground.action_cancel')}
                              </button>
                            </>
                          ) : (
                            <button
                              type="button"
                              className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)] hover:underline"
                              onClick={() => setConfirmDeleteId(shot.run_id)}
                              data-testid={`delete-${shot.run_id}`}
                            >
                              {t('playground.action_delete')}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* ── Comparaison (colonne droite) ──────────────────────────────── */}
      {compareA && compareB && (
        <div className="w-80 shrink-0 rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">{t('playground.comparison_title')}</p>
            <button
              type="button"
              onClick={() => { setCompareIds([null, null]); setCompareData([null, null]) }}
              className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)]"
              title={t('playground.compare_cancel')}
            >
              ✕
            </button>
          </div>
          <div className="space-y-3">
            {[compareA, compareB].map((detail, idx) => {
              const r = detail.results[0]
              return (
                <div key={idx} className="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3 space-y-2">
                  <div className="text-[10px] font-mono text-[var(--color-text-secondary)] truncate" title={`${detail.method} ${detail.path}`}>
                    {detail.method} {detail.path}
                  </div>
                  <VerdictBadge verdict={detail.waf_verdict ?? r?.waf_decision_observed} />
                  {r && (
                    <div className="text-xs space-y-0.5">
                      <div>
                        <span className="text-[var(--color-text-secondary)]">WAF HTTP </span>
                        <span className="font-mono text-[var(--color-text-primary)]">{r.target_behavior_observed?.http_status ?? '—'}</span>
                        {r.target_behavior_observed?.latency_ms != null && (
                          <span className="text-[var(--color-text-secondary)] ml-1 text-[10px]">{r.target_behavior_observed.latency_ms} ms</span>
                        )}
                      </div>
                      <div>
                        <span className="text-[var(--color-text-secondary)]">Baseline HTTP </span>
                        <span className="font-mono text-[var(--color-text-primary)]">{r.baseline_comparison?.http_status ?? '—'}</span>
                        {r.baseline_comparison?.latency_ms != null && (
                          <span className="text-[var(--color-text-secondary)] ml-1 text-[10px]">{r.baseline_comparison.latency_ms} ms</span>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
          {/* Mise en évidence des différences */}
          {(() => {
            const rA = compareA.results[0]
            const rB = compareB.results[0]
            const verdictA = compareA.waf_verdict ?? rA?.waf_decision_observed
            const verdictB = compareB.waf_verdict ?? rB?.waf_decision_observed
            if (!verdictA && !verdictB) return null
            if (verdictA === verdictB) {
              return (
                <p className="text-xs text-green-400">
                  {t('playground.compare_same_verdict', { verdict: verdictA ?? 'unknown' })}
                </p>
              )
            }
            return (
              <p className="text-xs text-yellow-400">
                {t('playground.compare_diff_verdict', { a: verdictA ?? 'unknown', b: verdictB ?? 'unknown' })}
              </p>
            )
          })()}
        </div>
      )}
      </div>
    </div>

    {/* ── Bibliothèque de payloads (colonne latérale) ─────────────────── */}
    {libraryOpen && (
      <>
        <div
          className="inv-playground-resize-handle"
          onMouseDown={handleResizeMouseDown}
          aria-hidden="true"
        />
        <div className="inv-playground-library-panel">
          <PayloadLibrary
            variant="panel"
            open={libraryOpen}
            onClose={() => setLibraryOpen(false)}
            onSendToPlayground={handleLibrarySendToPlayground}
            onSendToFuzzer={handleLibrarySendToFuzzer}
            fuzzerOpen={fuzzerOpen ?? false}
          />
        </div>
      </>
    )}
    </div>
  )
}

// ─── Route ────────────────────────────────────────────────────────────────────

const STATES: { value: RequestState; label: string }[] = [
  { value: 'blocked',  label: 'Bloqué'   },
  { value: 'detected', label: 'Détecté'  },
  { value: 'allowed',  label: 'Autorisé' },
  { value: 'unknown',  label: 'Inconnu'  },
]

const _TAB_VALUES = ['analyse', 'playground', 'encoder', 'fuzzer'] as const
type InvestigationTab = typeof _TAB_VALUES[number]

function _parseTab(raw: string | null): InvestigationTab {
  return _TAB_VALUES.includes(raw as InvestigationTab) ? (raw as InvestigationTab) : 'analyse'
}

export default function Investigation() {
  const { t } = useTranslation('ui')
  const [state, setState] = useState<RequestState>('blocked')
  const [selectedNode, setSelectedNode] = useState<'runner' | 'waf' | 'target' | null>(null)

  // F62 : activeTab piloté par ?tab= (bidirectionnel)
  const [searchParams, setSearchParams] = useSearchParams()
  const activeTab: InvestigationTab = _parseTab(searchParams.get('tab'))

  function setActiveTab(tab: InvestigationTab) {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev)
      next.set('tab', tab)
      return next
    }, { replace: true })
  }

  // Prefill encodeur → playground
  const [encoderPrefill, setEncoderPrefill] = useState<{ body?: string; path?: string } | null>(null)

  // Payload reçu de la librairie → fuzzer
  const [fuzzerLibraryPayload, setFuzzerLibraryPayload] = useState<string | null>(null)

  const data = makeData(state)

  function handleEncoderSendToPlayground(value: string, target: 'body' | 'path') {
    setEncoderPrefill(target === 'body' ? { body: value } : { path: value })
    setActiveTab('playground')
  }

  function handleLibraryPayloadToFuzzer(payload: PayloadItem) {
    setFuzzerLibraryPayload(payload.value)
    setActiveTab('fuzzer')
  }

  const TABS = [
    { key: 'analyse',    label: t('playground.tab_analyse') },
    { key: 'playground', label: t('playground.tab_label') },
    { key: 'encoder',    label: t('encoder.tab_label') },
    { key: 'fuzzer',     label: t('fuzzer.tab_label') },
  ] as const

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title="Analyse de requêtes"
        subtitle="Inspection détaillée du trajet requête → WAF → Target App."
        action={
          <Link
            to="/investigation/studio"
            className="rounded border border-sky-700 bg-sky-950 px-3 py-1.5 text-xs font-semibold text-sky-200 hover:bg-sky-900 whitespace-nowrap"
          >
            Investigation Studio →
          </Link>
        }
      />

      {/* Onglets */}
      <div className="flex gap-0 px-4 border-b border-[var(--color-border)] shrink-0 overflow-x-auto">
        {TABS.map(tab => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setActiveTab(tab.key as typeof activeTab)}
            aria-pressed={activeTab === tab.key}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
              activeTab === tab.key
                ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                : 'border-transparent text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
            }`}
            data-testid={`tab-${tab.key}`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Contenu onglet Analyse */}
      {activeTab === 'analyse' && (
        <div className="flex-1 min-h-0 flex flex-col gap-3 p-4 overflow-y-auto overflow-x-hidden">
          <div className="flex items-center gap-2 shrink-0">
            <div className="flex flex-1 gap-1.5">
              {STATES.map(s => (
                <button
                  key={s.value}
                  aria-pressed={state === s.value}
                  data-state={s.value}
                  onClick={() => { setState(s.value); setSelectedNode(null) }}
                  className="inv-state-btn"
                >
                  {s.label}
                </button>
              ))}
            </div>
            <span
              className="text-xs text-[var(--color-text-secondary)] shrink-0"
              data-testid="simulated-badge"
            >
              Données simulées
            </span>
          </div>
          <div className="overflow-x-auto w-full" style={{ flexShrink: 0 }}>
            <div style={{ height: 360, minWidth: 560, width: '100%' }}>
              <RequestJourney
                data={data}
                selectedNode={selectedNode}
                onSelectNode={setSelectedNode}
              />
            </div>
          </div>
          <div className="flex-1 min-h-0 grid gap-3 grid-cols-3">
            <div className="inv-panel-wrap" data-selected={selectedNode === 'runner'}>
              <RunnerPanel data={data} />
            </div>
            <div className="inv-panel-wrap" data-selected={selectedNode === 'waf'}>
              <WafPanel data={data} />
            </div>
            <div className="inv-panel-wrap" data-selected={selectedNode === 'target'}>
              <CiblePanel data={data} />
            </div>
          </div>
        </div>
      )}

      {/* Contenu onglet Playground */}
      {activeTab === 'playground' && (
        <PlaygroundTab
          encoderPrefill={encoderPrefill}
          onEncoderPrefillConsumed={() => setEncoderPrefill(null)}
          onLibraryPayload={handleLibraryPayloadToFuzzer}
          fuzzerOpen={true}
        />
      )}

      {/* Contenu onglet Encoder */}
      {activeTab === 'encoder' && (
        <EncoderDecoder onSendToPlayground={handleEncoderSendToPlayground} />
      )}

      {/* Contenu onglet Fuzzer */}
      {activeTab === 'fuzzer' && (
        <FuzzerTab
          onLibraryAdd={v => setFuzzerLibraryPayload(v)}
          libraryPayload={fuzzerLibraryPayload}
        />
      )}
    </main>
  )
}
