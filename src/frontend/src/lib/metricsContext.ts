/**
 * metricsContext.ts — Résolution du contexte na_context pour les métriques de matrice.
 *
 * resolveNaContext() traduit un na_reason brut en clé i18n contextuelle en croisant
 * les champs disponibles dans la réponse /api/runs/{id}/metrics, sans nouvelle API.
 *
 * 5 situations distinctes (plan §4) + avertissement couverture partielle (#6).
 * Le code brut `na_reason` reste accessible via data-na-reason pour le debug.
 */

export type MatrixType = 'detection_recall' | 'detection_fpr' | 'prevention_recall' | 'prevention_fpr'

export interface MetricValue {
  value: number | null
  numerator?: number
  denominator?: number
  na_reason?: string | null
}

export interface CoverageContext {
  eligible: number
  evaluated: number
  unknowns_count: number
  by_matrix?: {
    detection: { evaluated: number }
    prevention: { evaluated: number }
  }
}

/**
 * Résout la clé de contexte i18n pour un metric null.
 *
 * Retourne une clé dans le namespace domains:metrics.na_context.*
 * ou null si aucune situation reconnue (fallback vers na_reason brut).
 *
 * @param metric    La métrique à afficher (value === null)
 * @param coverage  Champs coverage depuis /api/runs/{id}/metrics
 * @param executionPath  Chemin d'exécution du run (A, B, C ou null)
 * @param matrixType     Type de métrique pour distinguer malveillant/bénin
 */
export function resolveNaContext(
  metric: MetricValue,
  coverage: CoverageContext,
  executionPath: string | null,
  matrixType: MatrixType,
): { key: string; params?: Record<string, unknown> } | null {
  if (metric.value !== null) return null

  // Situation 1 : non-applicabilité (chemin B ou C, WAF inactif)
  if (executionPath === 'B' || executionPath === 'C') {
    return { key: 'metrics.na_context.not_applicable' }
  }

  const eligible = coverage.eligible ?? 0
  const evaluated = coverage.evaluated ?? 0
  const unknowns = coverage.unknowns_count ?? 0

  // Situation 4 : scénarios éligibles mais aucun verdict établi
  if (eligible > 0 && evaluated === 0) {
    return { key: 'metrics.na_context.no_observations' }
  }

  // Situations 2 et 3 : absence de scénarios d'une classe
  // Pour recall (TP+FN) et fnr : concerne les malveillants
  // Pour fpr (FP+TN) et tnr : concerne les bénins
  const isRecallMetric = matrixType === 'detection_recall' || matrixType === 'prevention_recall'
  if (metric.na_reason === 'zero_denominator') {
    if (eligible > 0) {
      // Des scénarios éligibles existent mais le dénominateur est 0 pour cette métrique
      if (isRecallMetric) {
        return { key: 'metrics.na_context.no_malicious' }
      } else {
        return { key: 'metrics.na_context.no_benign' }
      }
    }
    // Situation 5 : couverture partielle (eligible=0 ou unknowns exclus)
    if (unknowns > 0) {
      return { key: 'metrics.na_context.partial_coverage' }
    }
  }

  return null
}

/**
 * Retourne la clé d'avertissement couverture partielle (#6) si applicable.
 * S'affiche EN PLUS de la valeur numérique quand unknowns_count > 0.
 */
export function resolvePartialWarning(
  coverage: CoverageContext,
): { key: string; params: Record<string, unknown> } | null {
  const unknowns = coverage.unknowns_count ?? 0
  if (unknowns > 0) {
    return { key: 'metrics.na_context.partial_coverage_warning', params: { count: unknowns } }
  }
  return null
}
