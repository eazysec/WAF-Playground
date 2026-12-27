// src/frontend/src/components/app/WafConfigPanel.tsx — Panneau config WAF expérimental (LOT-14)
//
// Permet de modifier le mode (blocage/inspection), le niveau de paranoïa (1-4)
// et le seuil d'anomalie (1-100) via POST /api/waf/config.
//
// Contraintes :
//   - Toutes les modifications sont bloquées si un shot est en cours
//     (shotInFlight=true) ou si un run actif est détecté (activeRuns > 0)
//   - Seuls les paramètres réellement modifiés sont envoyés au backend
//   - Le verdict WAF ne se déduit jamais du statut HTTP (principe conceptuel)
//   - Résultat théorique affiché uniquement si score ET seuil sont numériques

import { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '@/lib/dataProvider'

// ── Types ──────────────────────────────────────────────────────────────────────

interface WafConfig {
  paranoia_level?: number
  rule_engine?: string
  inbound_anomaly_threshold?: number
  crs_version?: string
  engine?: string
}

interface EnvStatus {
  status: string
  activeRuns: number
}

export interface WafConfigPanelProps {
  /** Vrai si le parent (PlaygroundTab) exécute un shot en cours. */
  shotInFlight?: boolean
  /** Appelé après chaque application réussie (permet au parent de rafraîchir). */
  onApplied?: () => void
}

// ── Composant ──────────────────────────────────────────────────────────────────

export function WafConfigPanel({ shotInFlight, onApplied }: WafConfigPanelProps) {
  const { t } = useTranslation('ui')

  // ── Données distantes ──────────────────────────────────────────────────────
  const [config, setConfig] = useState<WafConfig | null>(null)
  const [envStatus, setEnvStatus] = useState<EnvStatus | null>(null)
  const [loading, setLoading] = useState(true)

  // ── Modifications en attente ───────────────────────────────────────────────
  const [pendingEngine, setPendingEngine] = useState<string | null>(null)
  const [pendingPl, setPendingPl] = useState<number | null>(null)
  const [pendingThreshold, setPendingThreshold] = useState<number | null>(null)

  // ── Statut d'application ───────────────────────────────────────────────────
  const [applyStatus, setApplyStatus] = useState<'idle' | 'applying' | 'ok' | 'error'>('idle')
  const [applyMessage, setApplyMessage] = useState<string | null>(null)

  // ── UI ─────────────────────────────────────────────────────────────────────
  const [collapsed, setCollapsed] = useState(false)

  // ── Chargement ──────────────────────────────────────────────────────────────
  async function loadConfig() {
    setLoading(true)
    try {
      const [cfg, env] = await Promise.all([
        apiFetch<WafConfig>('/api/waf/config'),
        apiFetch<EnvStatus>('/api/resets/status'),
      ])
      setConfig(cfg)
      setEnvStatus(env)
    } catch {
      // erreur transitoire — on affiche ce qu'on a
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadConfig() }, [])

  // ── État dérivé ─────────────────────────────────────────────────────────────
  const runActive = (envStatus?.activeRuns ?? 0) > 0 || !!shotInFlight
  const disabled = runActive || applyStatus === 'applying'

  const effectiveEngine = pendingEngine ?? config?.rule_engine ?? 'blocking'
  const effectivePl = pendingPl ?? config?.paranoia_level ?? 1
  const effectiveThreshold = pendingThreshold ?? config?.inbound_anomaly_threshold ?? 5

  // Vrai uniquement si au moins une valeur diffère de la config actuelle
  const hasPending = pendingEngine !== null || pendingPl !== null || pendingThreshold !== null

  // ── Actions ─────────────────────────────────────────────────────────────────
  function resetPending() {
    setPendingEngine(null)
    setPendingPl(null)
    setPendingThreshold(null)
    setApplyStatus('idle')
    setApplyMessage(null)
  }

  function selectEngine(mode: string) {
    setPendingEngine(mode === (config?.rule_engine ?? 'blocking') ? null : mode)
  }

  function selectPl(pl: number) {
    setPendingPl(pl === (config?.paranoia_level ?? 1) ? null : pl)
  }

  function handleThresholdChange(raw: string) {
    const v = parseInt(raw, 10)
    if (isNaN(v) || v < 1 || v > 100) return
    setPendingThreshold(v === (config?.inbound_anomaly_threshold ?? 5) ? null : v)
  }

  async function handleApply() {
    if (!hasPending || disabled) return
    setApplyStatus('applying')
    setApplyMessage(null)

    const params: Record<string, unknown> = {}
    if (pendingEngine !== null) params.rule_engine = pendingEngine
    if (pendingPl !== null) params.paranoia_level = pendingPl
    if (pendingThreshold !== null) params.inbound_anomaly_threshold = pendingThreshold

    try {
      await apiFetch('/api/waf/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      })
      // Mise à jour optimiste de la config locale
      setConfig(prev => prev ? { ...prev, ...params } : null)
      setPendingEngine(null)
      setPendingPl(null)
      setPendingThreshold(null)
      setApplyStatus('ok')
      setApplyMessage(t('waf_config.applied_ok'))
      onApplied?.()
    } catch (e) {
      setApplyStatus('error')
      setApplyMessage(e instanceof Error ? e.message : 'Erreur lors de l\'application')
    }
  }

  // ── Rendu ───────────────────────────────────────────────────────────────────
  if (loading) {
    return (
      <div
        className="h-10 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
        data-testid="waf-config-loading"
      />
    )
  }

  return (
    <div
      className="rounded-lg border border-[var(--color-border)] bg-panel-surface"
      data-testid="waf-config-panel"
    >
      {/* En-tête */}
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-[var(--color-border)]">
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide shrink-0">
            {t('waf_config.panel_title')}
          </span>
          {/* Badge mode courant */}
          <span
            className={`text-[10px] font-medium px-1.5 py-0.5 rounded shrink-0 ${
              effectiveEngine === 'blocking'
                ? 'bg-red-900/40 text-red-300'
                : 'bg-blue-900/40 text-blue-300'
            }`}
            data-testid="waf-config-mode-badge"
          >
            {effectiveEngine === 'blocking'
              ? t('waf_config.mode_blocking')
              : t('waf_config.mode_inspection')}
          </span>
          {/* Indicateur modifications en attente */}
          {hasPending && (
            <span
              className="text-[10px] text-amber-400 truncate"
              data-testid="waf-config-pending"
            >
              {t('waf_config.pending_indicator')}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => setCollapsed(v => !v)}
          className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] shrink-0 ml-2"
          aria-expanded={!collapsed}
          aria-label={collapsed ? 'Déplier' : 'Replier'}
        >
          {collapsed ? '▸' : '▾'}
        </button>
      </div>

      {!collapsed && (
        <div className="p-4 space-y-3">
          {/* Bannière run en vol */}
          {runActive && (
            <div
              className="rounded-md bg-amber-900/30 border border-amber-700/50 px-3 py-2 text-xs text-amber-300"
              role="alert"
              data-testid="waf-config-run-banner"
            >
              {t('waf_config.run_active_banner')}
            </div>
          )}

          {/* Contrôles */}
          <div className="flex items-start gap-6 flex-wrap">
            {/* Sélecteur mode */}
            <div>
              <div className="text-xs text-[var(--color-text-secondary)] mb-1.5">
                {t('waf_config.mode_label')}
              </div>
              <div className="flex gap-1" role="group" aria-label={t('waf_config.mode_label')}>
                {(['blocking', 'inspection'] as const).map(mode => (
                  <button
                    key={mode}
                    type="button"
                    disabled={disabled}
                    onClick={() => selectEngine(mode)}
                    aria-pressed={effectiveEngine === mode}
                    data-testid={`waf-mode-${mode}`}
                    className={`px-3 py-1.5 text-xs rounded border transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${
                      effectiveEngine === mode
                        ? mode === 'blocking'
                          ? 'bg-red-900/50 border-red-700 text-red-200'
                          : 'bg-blue-900/50 border-blue-700 text-blue-200'
                        : 'border-[var(--color-border)] text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]'
                    }`}
                  >
                    {mode === 'blocking'
                      ? t('waf_config.mode_blocking')
                      : t('waf_config.mode_inspection')}
                  </button>
                ))}
              </div>
            </div>

            {/* Niveau de paranoïa */}
            <div>
              <div className="text-xs text-[var(--color-text-secondary)] mb-1.5">
                {t('waf_config.pl_label')}
              </div>
              <div className="flex gap-1" role="group" aria-label={t('waf_config.pl_label')}>
                {[1, 2, 3, 4].map(pl => (
                  <button
                    key={pl}
                    type="button"
                    disabled={disabled}
                    onClick={() => selectPl(pl)}
                    aria-pressed={effectivePl === pl}
                    data-testid={`waf-pl-${pl}`}
                    className={`w-9 h-8 text-xs rounded border transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${
                      effectivePl === pl
                        ? 'bg-[var(--color-accent)]/20 border-[var(--color-accent)] text-[var(--color-accent)]'
                        : 'border-[var(--color-border)] text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]'
                    }`}
                  >
                    {pl}
                  </button>
                ))}
              </div>
            </div>

            {/* Seuil d'anomalie */}
            <div>
              <label
                htmlFor="waf-threshold-input"
                className="block text-xs text-[var(--color-text-secondary)] mb-1.5"
              >
                {t('waf_config.threshold_label')}
              </label>
              <div className="flex items-center gap-1">
                <input
                  id="waf-threshold-input"
                  type="number"
                  min={1}
                  max={100}
                  disabled={disabled}
                  value={effectiveThreshold}
                  onChange={e => handleThresholdChange(e.target.value)}
                  className="w-20 rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1.5 text-xs text-[var(--color-text-primary)] font-mono text-center focus:outline-none focus:border-[var(--color-accent)] disabled:opacity-40"
                  data-testid="waf-config-threshold"
                />
                <span className="text-[10px] text-[var(--color-text-secondary)]">/ 100</span>
              </div>
            </div>
          </div>

          {/* Note pédagogique mode inspection */}
          {effectiveEngine === 'inspection' && (
            <div
              className="rounded-md bg-blue-900/20 border border-blue-700/40 px-3 py-2 text-xs text-blue-300"
              data-testid="waf-config-inspection-note"
            >
              {t('waf_config.inspection_note')}
            </div>
          )}

          {/* Boutons */}
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleApply}
              disabled={!hasPending || disabled}
              className="rounded-md bg-[var(--color-action)] px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-40 disabled:cursor-not-allowed"
              data-testid="waf-config-apply"
            >
              {applyStatus === 'applying'
                ? t('waf_config.applying')
                : t('waf_config.apply')}
            </button>
            {hasPending && (
              <button
                type="button"
                onClick={resetPending}
                disabled={applyStatus === 'applying'}
                className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)] disabled:opacity-40"
                data-testid="waf-config-reset"
              >
                {t('waf_config.reset')}
              </button>
            )}
          </div>

          {/* Message statut */}
          {applyMessage && (
            <p
              role="alert"
              className={`text-xs ${
                applyStatus === 'error'
                  ? 'text-[var(--color-sev-critical)]'
                  : 'text-green-400'
              }`}
              data-testid="waf-config-status"
            >
              {applyMessage}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
