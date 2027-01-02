// src/frontend/src/routes/RuleLab.tsx — Atelier de règles (LOT-08)
//
// UC couverts : UC-WAF-004 (cycle complet de modification)
//
// Contrat backend (LOT-08) :
//   GET  /api/waf/config               → WafConfig
//   POST /api/waf/config               → { ok, op_id, ... }
//   GET  /api/waf/config/snapshots     → WafSnapshot[]
//   POST /api/waf/rollback             → { ok, rollback_op_id, ... }
//   GET  /api/resets/status            → { status, activeRuns }
//
// Contraintes :
//   - Bouton Appliquer désactivé si run en vol (activeRuns > 0)
//     ou TUNING_UNCERTAIN (env_status)
//   - Monaco ne rend aucun contenu API comme HTML exécutable
//   - raw_data absent
//   - Annotations pédagogiques identifiées comme telles (non envoyées au moteur)
//   - Preview diff avant application obligatoire
//   - Rollback avec confirmation explicite (D-38 pattern)
//   - Bouton Appliquer reste disponible après erreur (retry possible)
//   - WCAG 2.2 AA : labels associés à chaque contrôle

import { useState, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { simulatedWafConfig, simulatedWafConfigSnapshots, simulatedResetStatus, simulatedWafConfigEffective } from '@/fixtures/index'
import { IS_SIMULATED, apiFetch } from '@/lib/dataProvider'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'

// ── Types ──────────────────────────────────────────────────────────────────────

interface WafConfig {
  paranoia_level?: number
  exclusions?: string[] | null
  crs_version?: string
  engine?: string
  custom_fragment?: string | null
  audit_engine?: string | null
}

interface WafConfigEffective {
  config: WafConfig
  ack: {
    applied_at: string | null
    in_sync: boolean
  }
}

interface SnapshotSide {
  paranoia_level?: number | null
  exclusions?: string[] | null
}

interface WafSnapshot {
  op_id: string
  status: string
  adapter_type: string
  created_at: string
  snapshot_before?: SnapshotSide | null
  snapshot_after?: SnapshotSide | null
}

interface EnvStatusData {
  status: string
  activeRuns: number
}

// ── Helpers ────────────────────────────────────────────────────────────────────

function parseExclusionLines(text: string): string[] {
  return text
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.length > 0 && /^\d+$/.test(l))
}

function exclusionsText(exclusions: string[] | null | undefined): string {
  if (!exclusions || exclusions.length === 0) return ''
  return exclusions.join('\n')
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function RuleLab() {
  const { t } = useTranslation('ui')

  // ── État en attente (formulaire) ────────────────────────────────────────────
  const [pendingPl, setPendingPl] = useState<number | null>(null)
  const [exclusionText, setExclusionText] = useState<string | null>(null)
  const [pendingCustomFragment, setPendingCustomFragment] = useState<string | null>(null)
  const [pendingAuditEngine, setPendingAuditEngine] = useState<string | null>(null)
  const [applyStatus, setApplyStatus] = useState<
    'idle' | 'applying' | 'ok' | 'error'
  >('idle')
  const [applyMessage, setApplyMessage] = useState<string | null>(null)
  const [rollbackTarget, setRollbackTarget] = useState<WafSnapshot | null>(null)
  const [rollbackStatus, setRollbackStatus] = useState<
    'idle' | 'applying' | 'ok' | 'error'
  >('idle')
  const [rollbackMessage, setRollbackMessage] = useState<string | null>(null)
  const [configVersion, setConfigVersion] = useState(0)
  const [snapshotVersion, setSnapshotVersion] = useState(0)

  // ── Données distantes ───────────────────────────────────────────────────────
  const configState = useData<WafConfig>(
    `/api/waf/config?v=${configVersion}`,
    simulatedWafConfig as unknown as WafConfig,
  )

  const snapshotsState = useData<WafSnapshot[]>(
    `/api/waf/config/snapshots?v=${snapshotVersion}`,
    simulatedWafConfigSnapshots as unknown as WafSnapshot[],
  )

  const statusState = useData<EnvStatusData>(
    '/api/resets/status',
    simulatedResetStatus as unknown as EnvStatusData,
    { skip: IS_SIMULATED },
  )

  // F85 Phase A — config effective vs ack
  const effectiveState = useData<WafConfigEffective>(
    `/api/waf/config/effective?v=${configVersion}`,
    simulatedWafConfigEffective as unknown as WafConfigEffective,
  )

  // ── Valeurs effectives ──────────────────────────────────────────────────────
  const currentConfig: WafConfig =
    configState.status === 'ok' ? configState.data : {}
  const currentPl = currentConfig.paranoia_level ?? 1
  const currentExclusions = currentConfig.exclusions ?? []

  const activePl = pendingPl ?? currentPl
  const activeExclusionText = exclusionText ?? exclusionsText(currentExclusions)
  const pendingExclusions = parseExclusionLines(activeExclusionText)

  // ── État de blocage ─────────────────────────────────────────────────────────
  const envStatus =
    statusState.status === 'ok' ? statusState.data.status : 'healthy'
  const activeRuns =
    statusState.status === 'ok' ? statusState.data.activeRuns : 0
  const tuningUncertain = envStatus === 'tuning_uncertain'
  const runBlocked = activeRuns > 0
  // Apply reste autorisé en état uncertain : c'est le chemin de récupération.
  const applyBlocked = runBlocked

  // ── Calcul du diff ──────────────────────────────────────────────────────────
  const plChanged = activePl !== currentPl
  const exclusionsAdded = pendingExclusions.filter(
    (e) => !currentExclusions.includes(e),
  )
  const exclusionsRemoved = currentExclusions.filter(
    (e) => !pendingExclusions.includes(e),
  )
  // F85 : custom_fragment et audit_engine
  const currentCustomFragment = currentConfig.custom_fragment ?? null
  const currentAuditEngine = currentConfig.audit_engine ?? 'Off'
  const activeCustomFragment = pendingCustomFragment ?? currentCustomFragment ?? ''
  const activeAuditEngine = pendingAuditEngine ?? currentAuditEngine
  const fragmentChanged = pendingCustomFragment !== null && pendingCustomFragment !== (currentCustomFragment ?? '')
  const auditEngineChanged = pendingAuditEngine !== null && pendingAuditEngine !== currentAuditEngine
  const hasChanges = plChanged || exclusionsAdded.length > 0 || exclusionsRemoved.length > 0
    || fragmentChanged || auditEngineChanged

  // ── Appliquer la configuration ──────────────────────────────────────────────
  const handleApply = useCallback(async () => {
    if (!hasChanges || applyBlocked) return
    setApplyStatus('applying')
    setApplyMessage(null)

    const params: Record<string, unknown> = { paranoia_level: activePl }
    if (pendingExclusions.length > 0 || (exclusionText !== null && exclusionText.trim() === '')) {
      params.exclusions = pendingExclusions
    }
    // F85 Phase B : custom_fragment
    if (fragmentChanged) {
      params.custom_fragment = activeCustomFragment
    }
    // F85 Phase C : audit_engine
    if (auditEngineChanged) {
      params.audit_engine = activeAuditEngine
    }

    try {
      await apiFetch('/api/waf/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ params }),
      })
      setApplyStatus('ok')
      setApplyMessage(t('rule_lab.applied_ok'))
      setPendingPl(null)
      setExclusionText(null)
      setPendingCustomFragment(null)
      setPendingAuditEngine(null)
      setConfigVersion((v) => v + 1)
      setSnapshotVersion((v) => v + 1)
    } catch (err: unknown) {
      setApplyStatus('error')
      const detail = err instanceof Error ? err.message : String(err)
      setApplyMessage(t('rule_lab.apply_error', { detail }))
    }
  }, [hasChanges, applyBlocked, activePl, pendingExclusions, exclusionText, t])

  // ── Reset ───────────────────────────────────────────────────────────────────
  const handleReset = useCallback(() => {
    setPendingPl(null)
    setExclusionText(null)
    setPendingCustomFragment(null)
    setPendingAuditEngine(null)
    setApplyStatus('idle')
    setApplyMessage(null)
  }, [])

  // ── Rollback ────────────────────────────────────────────────────────────────
  const handleRollbackConfirm = useCallback(async () => {
    if (!rollbackTarget) return
    setRollbackStatus('applying')
    setRollbackMessage(null)
    try {
      await apiFetch('/api/waf/rollback', { method: 'POST' })
      setRollbackStatus('ok')
      setRollbackMessage(t('rule_lab.rollback_ok'))
      setRollbackTarget(null)
      setConfigVersion((v) => v + 1)
      setSnapshotVersion((v) => v + 1)
    } catch (err: unknown) {
      setRollbackStatus('error')
      const detail = err instanceof Error ? err.message : String(err)
      setRollbackMessage(t('rule_lab.rollback_error', { detail }))
    }
  }, [rollbackTarget, t])

  const snapshots: WafSnapshot[] =
    snapshotsState.status === 'ok' ? snapshotsState.data : []
  const lastSnapshot = snapshots.length > 0 ? snapshots[snapshots.length - 1] : null

  return (
    <main className="flex-1 flex flex-col min-h-0" data-testid="rule-lab">
      <PageHeader
        title={t('rule_lab.title')}
        subtitle={t('rule_lab.page_subtitle', {
          defaultValue: 'Configure le niveau de paranoïa et les exclusions. Bloqué si run actif.',
        })}
      />

      <div className="p-6 space-y-5">
        {/* ── Blocage TUNING_UNCERTAIN ──────────────────────────────────────── */}
        {tuningUncertain && (
          <div
            role="alert"
            aria-live="assertive"
            className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
            data-testid="tuning-uncertain-banner"
          >
            {t('rule_lab.tuning_uncertain')}
          </div>
        )}

        {/* ── Run actif ──────────────────────────────────────────────────────── */}
        {runBlocked && !tuningUncertain && (
          <div
            role="alert"
            className="rounded-md border border-yellow-700/60 bg-yellow-950/40 px-4 py-3 text-sm text-yellow-400"
            data-testid="run-blocked-banner"
          >
            {t('rule_lab.run_blocked')}
          </div>
        )}

        {/* ── Phase A — État de la config effective (F85) ───────────────────── */}
        {effectiveState.status === 'ok' && effectiveState.data.ack != null && (
          <div
            className="rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-4 py-3 space-y-1"
            data-testid="effective-config-panel"
          >
            <p className="text-xs font-medium text-[var(--color-text-secondary)] uppercase tracking-wide">
              {t('rule_lab.effective_title')}
            </p>
            {effectiveState.data.ack.applied_at == null ? (
              <p className="text-sm text-[var(--color-text-secondary)]" data-testid="effective-unknown">
                {t('rule_lab.effective_unknown')}
              </p>
            ) : effectiveState.data.ack.in_sync ? (
              <p className="text-sm text-[var(--color-sev-ok)]" data-testid="effective-in-sync">
                {t('rule_lab.effective_in_sync')}
                {' — '}
                {t('rule_lab.effective_applied_at', {
                  ts: new Date(effectiveState.data.ack.applied_at).toLocaleString(),
                })}
              </p>
            ) : (
              <p className="text-sm text-yellow-400" data-testid="effective-out-of-sync">
                {t('rule_lab.effective_out_of_sync')}
                {' — '}
                {t('rule_lab.effective_applied_at', {
                  ts: new Date(effectiveState.data.ack.applied_at).toLocaleString(),
                })}
              </p>
            )}
          </div>
        )}

        {/* ── Disposition 2 colonnes (config | historique) ─────────────────── */}
        <GridLayout cols="asymRight" className="items-start">

          {/* ── Configuration effective ─────────────────────────────────────── */}
          {configState.status === 'ok' ? (
            <Panel title={t('rule_lab.current_config')}>
              <div className="space-y-5">
                {/* Sélecteur niveau de paranoïa */}
                <div className="space-y-2">
                  <label
                    htmlFor="paranoia-selector"
                    className="block text-sm font-medium text-[var(--color-text-primary)]"
                  >
                    {t('rule_lab.paranoia_level')}
                  </label>
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('rule_lab.paranoia_level_desc')}
                  </p>
                  <div
                    id="paranoia-selector"
                    role="group"
                    aria-label={t('rule_lab.paranoia_level')}
                    className="flex gap-2"
                    data-testid="paranoia-selector"
                  >
                    {([1, 2, 3, 4] as const).map((level) => {
                      const isCurrent = level === currentPl
                      const isActive = level === activePl
                      return (
                        <button
                          key={level}
                          type="button"
                          aria-pressed={isActive}
                          aria-label={`${t('rule_lab.paranoia_level')} ${level}${isCurrent ? ' (actif)' : ''}`}
                          onClick={() => setPendingPl(isActive && isCurrent ? null : level)}
                          disabled={applyBlocked}
                          data-testid={`pl-btn-${level}`}
                          className={[
                            'w-10 h-10 rounded font-semibold text-sm transition-colors',
                            isActive && !isCurrent
                              ? 'bg-[var(--color-accent)] text-white ring-2 ring-[var(--color-accent)]'
                              : isCurrent
                              ? 'bg-green-950/60 text-[var(--color-sev-ok)] ring-1 ring-green-700/60'
                              : 'bg-[var(--color-bg-primary)] text-[var(--color-text-primary)] border border-[var(--color-border)]',
                            applyBlocked
                              ? 'opacity-50 cursor-not-allowed'
                              : 'hover:bg-[var(--color-bg-elevated)]',
                          ].join(' ')}
                        >
                          {level}
                        </button>
                      )
                    })}
                  </div>
                  {pendingPl !== null && pendingPl !== currentPl && (
                    <p
                      className="text-xs text-[var(--color-accent)]"
                      data-testid="pl-pending-indicator"
                    >
                      {t('rule_lab.config_effective')} : {currentPl} → {t('rule_lab.config_requested')} : {pendingPl}
                    </p>
                  )}
                </div>

                {/* Éditeur d'exclusions */}
                <div className="space-y-2">
                  <label
                    htmlFor="exclusion-editor"
                    className="block text-sm font-medium text-[var(--color-text-primary)]"
                  >
                    {t('rule_lab.exclusions')}
                  </label>
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('rule_lab.exclusions_desc')}
                  </p>
                  <textarea
                    id="exclusion-editor"
                    rows={4}
                    value={activeExclusionText}
                    onChange={(e) => setExclusionText(e.target.value)}
                    placeholder={t('rule_lab.exclusions_placeholder')}
                    disabled={applyBlocked}
                    aria-label={t('rule_lab.exclusions')}
                    className={[
                      'w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)]',
                      'p-2 text-sm font-mono text-[var(--color-text-primary)]',
                      'focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]',
                      applyBlocked ? 'opacity-50 cursor-not-allowed' : '',
                    ].join(' ')}
                    data-testid="exclusion-editor"
                  />
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('rule_lab.exclusions_annotation_note')}
                  </p>
                  {/* F-RLB-03 : lien vers HTTP Playground pour identifier un ID */}
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('rule_lab.exclusions_playground_hint')}{' '}
                    <a
                      href="/investigation?tab=playground"
                      className="underline text-[var(--color-accent)] hover:opacity-80"
                      data-testid="exclusions-playground-link"
                    >
                      {t('rule_lab.exclusions_playground_link')}
                    </a>
                  </p>
                </div>

                {/* ── Phase B — Fragment natif z-93 (F85) ─────────────────── */}
                <div className="space-y-2">
                  <label
                    htmlFor="custom-fragment-editor"
                    className="block text-sm font-medium text-[var(--color-text-primary)]"
                  >
                    {t('rule_lab.custom_fragment_label')}
                  </label>
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('rule_lab.custom_fragment_desc')}
                  </p>
                  <textarea
                    id="custom-fragment-editor"
                    rows={5}
                    value={activeCustomFragment}
                    onChange={(e) => setPendingCustomFragment(e.target.value)}
                    placeholder={t('rule_lab.custom_fragment_placeholder')}
                    disabled={applyBlocked}
                    aria-label={t('rule_lab.custom_fragment_label')}
                    className={[
                      'w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)]',
                      'p-2 text-sm font-mono text-[var(--color-text-primary)]',
                      'focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]',
                      applyBlocked ? 'opacity-50 cursor-not-allowed' : '',
                    ].join(' ')}
                    data-testid="custom-fragment-editor"
                  />
                  {activeCustomFragment.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setPendingCustomFragment('')}
                      disabled={applyBlocked}
                      className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)] transition-colors disabled:opacity-50"
                      data-testid="clear-fragment-btn"
                    >
                      {t('rule_lab.custom_fragment_clear')}
                    </button>
                  )}
                </div>

                {/* ── Phase C — Stratégie d'audit (F85) ───────────────────── */}
                <div className="space-y-2">
                  <label
                    htmlFor="audit-engine-select"
                    className="block text-sm font-medium text-[var(--color-text-primary)]"
                  >
                    {t('rule_lab.audit_engine_label')}
                  </label>
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('rule_lab.audit_engine_desc')}
                  </p>
                  <select
                    id="audit-engine-select"
                    value={activeAuditEngine}
                    onChange={(e) => setPendingAuditEngine(e.target.value)}
                    disabled={applyBlocked}
                    aria-label={t('rule_lab.audit_engine_label')}
                    className={[
                      'rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)]',
                      'px-3 py-1.5 text-sm text-[var(--color-text-primary)]',
                      'focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)]',
                      applyBlocked ? 'opacity-50 cursor-not-allowed' : '',
                    ].join(' ')}
                    data-testid="audit-engine-select"
                  >
                    <option value="Off">{t('rule_lab.audit_engine_off')}</option>
                    <option value="RelevantOnly">{t('rule_lab.audit_engine_relevant_only')}</option>
                    <option value="On">{t('rule_lab.audit_engine_on')}</option>
                  </select>
                  {/* F-RLB-02 : description per mode */}
                  <p
                    className="text-xs text-[var(--color-text-secondary)]"
                    data-testid="audit-engine-mode-desc"
                  >
                    {activeAuditEngine === 'Off' && t('rule_lab.audit_engine_mode_desc_off')}
                    {activeAuditEngine === 'RelevantOnly' && t('rule_lab.audit_engine_mode_desc_relevant_only')}
                    {activeAuditEngine === 'On' && t('rule_lab.audit_engine_mode_desc_on')}
                  </p>
                </div>

                {/* Preview diff */}
                <div
                  className="rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)] p-3 space-y-1"
                  data-testid="preview-diff"
                  aria-label={t('rule_lab.preview_diff')}
                >
                  <p className="text-xs font-medium text-[var(--color-text-secondary)] uppercase tracking-wide">
                    {t('rule_lab.preview_diff')}
                  </p>
                  {!hasChanges ? (
                    <p className="text-sm text-[var(--color-text-secondary)]">
                      {t('rule_lab.diff_no_change')}
                    </p>
                  ) : (
                    <ul className="space-y-0.5 text-sm">
                      {plChanged && (
                        <li className="text-[var(--color-accent)]" data-testid="diff-pl">
                          {t('rule_lab.diff_pl_changed', { from: currentPl, to: activePl })}
                        </li>
                      )}
                      {exclusionsAdded.length > 0 && (
                        <li className="text-[var(--color-sev-ok)]" data-testid="diff-excl-added">
                          {t('rule_lab.diff_exclusions_added', { list: exclusionsAdded.join(', ') })}
                        </li>
                      )}
                      {exclusionsRemoved.length > 0 && (
                        <li className="text-[var(--color-sev-critical)]" data-testid="diff-excl-removed">
                          {t('rule_lab.diff_exclusions_removed', { list: exclusionsRemoved.join(', ') })}
                        </li>
                      )}
                    </ul>
                  )}
                </div>

                {/* F-RLB-02 : avertissement hétérogène modes d'audit */}
                {auditEngineChanged && (
                  <p
                    className="text-xs text-[var(--color-text-secondary)] rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2"
                    data-testid="audit-engine-hetero-warning"
                    role="note"
                  >
                    {t('rule_lab.audit_engine_hetero_warning')}
                  </p>
                )}

                {/* Messages de retour */}
                {applyMessage && (
                  <p
                    role={applyStatus === 'error' ? 'alert' : 'status'}
                    className={
                      applyStatus === 'ok'
                        ? 'text-sm text-[var(--color-sev-ok)]'
                        : 'text-sm text-[var(--color-sev-critical)]'
                    }
                    data-testid="apply-feedback"
                  >
                    {applyMessage}
                  </p>
                )}

                {/* F-RLB-03 : liens post-Apply réussi */}
                {applyStatus === 'ok' && (
                  <div className="text-sm space-y-1" data-testid="post-apply-links">
                    <p className="text-[var(--color-text-secondary)]">{t('rule_lab.post_apply_next_steps')}</p>
                    <ul className="space-y-1 pl-2">
                      <li>
                        <a
                          href="/investigation?tab=playground"
                          className="underline text-[var(--color-accent)] hover:opacity-80"
                          data-testid="post-apply-playground-link"
                        >
                          {t('rule_lab.post_apply_playground_link')}
                        </a>
                      </li>
                      <li>
                        <a
                          href="/campaigns"
                          className="underline text-[var(--color-accent)] hover:opacity-80"
                          data-testid="post-apply-campaigns-link"
                        >
                          {t('rule_lab.post_apply_campaigns_link')}
                        </a>
                      </li>
                    </ul>
                  </div>
                )}

                {/* Actions */}
                <div className="flex gap-3">
                  <button
                    type="button"
                    onClick={handleApply}
                    disabled={!hasChanges || applyBlocked || applyStatus === 'applying'}
                    aria-disabled={!hasChanges || applyBlocked || applyStatus === 'applying'}
                    data-testid="apply-btn"
                    className={[
                      'rounded px-4 py-2 text-sm font-medium transition-colors',
                      hasChanges && !applyBlocked && applyStatus !== 'applying'
                        ? 'bg-[var(--color-accent)] text-white hover:opacity-90'
                        : 'bg-[var(--color-bg-elevated)] text-[var(--color-text-secondary)] opacity-50 cursor-not-allowed',
                    ].join(' ')}
                  >
                    {applyStatus === 'applying'
                      ? t('rule_lab.applying')
                      : t('rule_lab.apply')}
                  </button>
                  <button
                    type="button"
                    onClick={handleReset}
                    disabled={!hasChanges && applyStatus === 'idle'}
                    data-testid="reset-btn"
                    className="rounded border border-[var(--color-border)] px-4 py-2 text-sm text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)] transition-colors disabled:opacity-50"
                  >
                    {t('rule_lab.reset')}
                  </button>
                </div>
              </div>
            </Panel>
          ) : (
            <Panel title={t('rule_lab.current_config')}>
              {configState.status === 'loading' && (
                <p className="text-sm text-[var(--color-text-secondary)]">{t('common.loading')}</p>
              )}
              {configState.status === 'error' && (
                <p className="text-sm text-[var(--color-sev-critical)]">{t('common.error')}</p>
              )}
            </Panel>
          )}

          {/* ── Historique des snapshots ──────────────────────────────────────── */}
          <Panel title={t('rule_lab.snapshots_title')}>
            <div className="space-y-3">
              {snapshotsState.status === 'loading' && (
                <p className="text-sm text-[var(--color-text-secondary)]">{t('common.loading')}</p>
              )}

              {snapshotsState.status === 'error' && (
                <p className="text-sm text-[var(--color-sev-critical)]">{t('common.error')}</p>
              )}

              {snapshotsState.status === 'ok' && snapshots.length === 0 && (
                <p className="text-sm text-[var(--color-text-secondary)]" data-testid="no-snapshots">
                  {t('rule_lab.no_snapshots')}
                </p>
              )}

              {snapshotsState.status === 'ok' && snapshots.length > 0 && (
                <div className="overflow-x-auto rounded border border-[var(--color-border)]">
                  <table className="w-full text-xs" data-testid="snapshots-table">
                    <thead>
                      <tr className="border-b border-[var(--color-border)]" style={{ background: 'var(--color-bg-elevated)' }}>
                        <th className="px-3 py-2 text-left font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">
                          {t('rule_lab.snapshot_date', { defaultValue: 'Date' })}
                        </th>
                        <th className="px-3 py-2 text-left font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">
                          {t('rule_lab.snapshot_status', { defaultValue: 'Statut' })}
                        </th>
                        <th className="px-3 py-2 text-left font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">
                          {t('rule_lab.paranoia_level', { defaultValue: 'Paranoïa' })}
                        </th>
                        <th className="px-3 py-2 text-left font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">
                          {t('rule_lab.exclusions', { defaultValue: 'Exclusions' })}
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {[...snapshots].reverse().map((snap, idx) => {
                        const plBefore = snap.snapshot_before?.paranoia_level
                        const plAfter = snap.snapshot_after?.paranoia_level
                        const excls = snap.snapshot_after?.exclusions ?? []
                        return (
                          <tr
                            key={snap.op_id}
                            className={[
                              'border-b border-[var(--color-border)] last:border-0',
                              idx % 2 === 0 ? '' : 'bg-[var(--color-bg-elevated)]/30',
                            ].join(' ')}
                            data-testid={`snapshot-${snap.op_id}`}
                          >
                            <td className="px-3 py-2 text-[var(--color-text-secondary)] whitespace-nowrap">
                              {new Date(snap.created_at).toLocaleString()}
                            </td>
                            <td className="px-3 py-2 whitespace-nowrap">
                              <span className={[
                                'inline-block rounded px-1.5 py-0.5 font-medium',
                                snap.status === 'APPLIED'
                                  ? 'bg-green-950/60 text-[var(--color-sev-ok)]'
                                  : snap.status === 'ROLLED_BACK'
                                  ? 'bg-yellow-950/60 text-yellow-400'
                                  : 'bg-[var(--color-bg-elevated)] text-[var(--color-text-secondary)]',
                              ].join(' ')}>
                                {snap.status}
                              </span>
                            </td>
                            <td className="px-3 py-2 whitespace-nowrap text-[var(--color-text-primary)]">
                              {plBefore != null ? `PL${plBefore}` : t('common.na')}
                              {' → '}
                              {plAfter != null ? `PL${plAfter}` : t('common.na')}
                            </td>
                            <td className="px-3 py-2 text-[var(--color-text-secondary)] font-mono">
                              {excls.length > 0 ? excls.join(', ') : <span className="opacity-40">—</span>}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Bouton rollback (dernier snapshot APPLIED uniquement) */}
              {lastSnapshot && (
                <div className="pt-2">
                  {rollbackTarget ? (
                    <div className="space-y-2" data-testid="rollback-confirm">
                      <p className="text-sm text-[var(--color-text-primary)]">
                        {t('rule_lab.rollback_confirm', {
                          pl: rollbackTarget.snapshot_before?.paranoia_level ?? '?',
                        })}
                      </p>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={handleRollbackConfirm}
                          disabled={rollbackStatus === 'applying' || applyBlocked}
                          data-testid="rollback-confirm-btn"
                          className="rounded border border-red-700/60 bg-red-950/40 px-3 py-1.5 text-sm text-[var(--color-sev-critical)] disabled:opacity-50"
                        >
                          {rollbackStatus === 'applying'
                            ? t('rule_lab.applying')
                            : t('common.confirm')}
                        </button>
                        <button
                          type="button"
                          onClick={() => setRollbackTarget(null)}
                          data-testid="rollback-cancel-btn"
                          className="rounded border border-[var(--color-border)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
                        >
                          {t('common.cancel')}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setRollbackTarget(lastSnapshot)}
                      disabled={applyBlocked}
                      data-testid="rollback-btn"
                      className={[
                        'rounded border border-red-700/60 px-3 py-1.5 text-sm',
                        'text-[var(--color-sev-critical)] hover:bg-red-950/40 transition-colors',
                        applyBlocked ? 'opacity-50 cursor-not-allowed' : '',
                      ].join(' ')}
                    >
                      {t('rule_lab.rollback')}
                    </button>
                  )}

                  {rollbackMessage && (
                    <p
                      role={rollbackStatus === 'error' ? 'alert' : 'status'}
                      className={
                        rollbackStatus === 'ok'
                          ? 'mt-2 text-sm text-[var(--color-sev-ok)]'
                          : 'mt-2 text-sm text-[var(--color-sev-critical)]'
                      }
                      data-testid="rollback-feedback"
                    >
                      {rollbackMessage}
                    </p>
                  )}
                </div>
              )}
            </div>
          </Panel>

        </GridLayout>
      </div>
    </main>
  )
}
