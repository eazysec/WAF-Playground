/**
 * Modèle de données WAF-agnostique pour RequestJourney et InvestigationPanel.
 * Les champs spécifiques à un moteur (ex. ModSecurity phase, Coraza action)
 * sont représentés via des métadonnées libres dans `engineMeta`.
 */

export type RequestState = 'allowed' | 'detected' | 'blocked' | 'unknown'

export type ConfidenceLevel =
  | 'confirmed'   // signal explicite du WAF
  | 'inferred'    // déduit du code HTTP ou du log partiel
  | 'unknown'     // aucune donnée disponible

export interface JourneyRule {
  id: string
  description?: string
  role?: 'contribution' | 'evaluation'
  score?: number          // null = non fourni par ce moteur
  phase?: number          // ModSecurity phases 1-5 — optionnel, WAF-agnostique
  evidence?: string       // extrait du payload ayant déclenché la règle
  owaspRef?: string       // ex. "A03:2021"
  cweRef?: string         // ex. "CWE-89"
}

export interface JourneyRequest {
  id?: string
  campaignId?: string
  method: string
  uri: string
  headers?: Record<string, string>
  bodyExcerpt?: string    // tronqué à 2 Ko
  originalPath?: string   // chemin brut reçu par le WAF
  normalizedPath?: string // chemin après normalisation (si connu)
}

export interface JourneyWaf {
  engine: string          // "ModSecurity", "Coraza", "AWS WAF" — nom libre
  version?: string
  rulesTriggered: JourneyRule[]
  anomalyScore?: number
  anomalyThreshold?: number
  decision: RequestState
  decisionConfidence: ConfidenceLevel
  decisionReason?: string // explication libre, WAF-agnostique
  processingTimeMs?: number
  engineMeta?: Record<string, unknown> // données moteur-spécifiques non affichées en brut
}

export interface JourneyTarget {
  url: string
  reached: boolean | null // null = inconnu
  reachedConfidence: ConfidenceLevel
  processingTimeMs?: number
}

export interface JourneyResponse {
  statusCode?: number
  source: 'waf' | 'target' | 'unknown'
  sourceConfidence: ConfidenceLevel
  headers?: Record<string, string>
  bodyExcerpt?: string
  latencyMs?: number
}

export interface JourneyData {
  request: JourneyRequest
  waf: JourneyWaf
  target: JourneyTarget
  response: JourneyResponse
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

export const STATE_COLORS: Record<RequestState, string> = {
  allowed:  '#22c55e',
  detected: '#eab308',
  blocked:  '#ef4444',
  unknown:  '#6b7280',
}

export const STATE_LABELS: Record<RequestState, string> = {
  allowed:  'Autorisé',
  detected: 'Détecté',
  blocked:  'Bloqué',
  unknown:  'Inconnu',
}

export const CONFIDENCE_LABELS: Record<ConfidenceLevel, string> = {
  confirmed: 'Confirmé',
  inferred:  'Inféré',
  unknown:   'Non disponible',
}
