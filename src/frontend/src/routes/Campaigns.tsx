// src/frontend/src/routes/Campaigns.tsx — Campagnes (T-07-D)
// UC couverts : UC-CAMP-001 à UC-CAMP-006
// États run : PENDING, ADAPTER_READY, RUNNING, COMPLETED, FAILED, INTERRUPTED, CANCELLED
// D-32 : seuls les scénarios validés sont acceptés dans un corpus — erreur explicite sinon.
// D-36 : ADAPTER_READY → instruction CLI affichée, 0 bouton de bascule.

import { useState, useEffect, useCallback, useRef } from 'react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Terminal, Plus, X, AlertCircle } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { usePolling } from '@/hooks/usePolling'
import { simulatedCampaigns, simulatedScenarios, simulatedAdapters } from '@/fixtures/index'
import { apiFetch, IS_SIMULATED } from '@/lib/dataProvider'
import { getOrCreateSessionId } from '@/lib/session'
import { formatCompleteness } from '@/lib/formatCompleteness'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { PollingIndicator } from '@/components/app/PollingIndicator'

// ── Types ──────────────────────────────────────────────────────────────────────

type RunStatus =
  | 'PENDING'
  | 'ADAPTER_READY'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'INTERRUPTED'
  | 'CANCELLED'

interface Run {
  id: string
  campaignId?: string
  adapterType?: string
  executionPath?: string | null
  executionId?: string
  status: RunStatus
  heartbeatAt?: string | null
  reservedAt?: string | null
  completedAt?: string | null
  createdAt?: string
  runSnapshotId?: string | null
  experimentId?: string | null
  experimentOrder?: number | null
  targetMode?: string | null
  metrics?: {
    recall_det: number | null
    fpr_det: number | null
    na_reason: string | null
  }
  data_completeness?: string
  dataCompleteness?: string
}

interface Campaign {
  id: string
  name: string
  description?: string
  status: string
  createdAt?: string
  updatedAt?: string
}

interface CampaignListResponse {
  items: Campaign[]
  total: number
}

interface ScenarioListResponse {
  items: Array<{
    id: string
    name: string
    classification: string
    validated: boolean
    description?: string
  }>
  total: number
}

interface AdapterListResponse {
  items: Array<{ id: string; name: string; version?: string; adapterType: string }>
  total: number
}

// ── Classification labels ──────────────────────────────────────────────────────

const CLASSIFICATION_LABELS: Record<string, string> = {
  malicious: 'Malveillants',
  benign: 'Bénins',
  ambiguous: 'Ambigus',
  unknown: 'Inconnus',
}
const CLASSIFICATION_ORDER = ['malicious', 'benign', 'ambiguous', 'unknown']
const CLASSIFICATION_COLORS: Record<string, string> = {
  malicious: 'text-red-400',
  benign: 'text-green-400',
  ambiguous: 'text-yellow-400',
  unknown: 'text-gray-400',
}

// ── Helpers libellés ───────────────────────────────────────────────────────────

function wafLabel(adapterType?: string): string {
  if (adapterType === 'coraza-crs') return 'Coraza + CRS'
  if (adapterType === 'modsecurity-crs') return 'ModSecurity + CRS'
  if (adapterType === 'no-waf') return 'Aucun WAF'
  return adapterType ?? 'WAF inconnu'
}

function pathLabel(path?: string | null): string {
  if (path === 'A') return 'A · WAF actif'
  if (path === 'B') return 'B · WAF transparent'
  if (path === 'C') return 'C · Baseline directe'
  return path ?? '—'
}

const TARGET_MODE_STYLES: Record<string, string> = {
  simulate: 'border-blue-700/60 text-blue-400',
  observe:  'border-gray-700/60 text-gray-400',
  secure:   'border-green-700/60 text-green-400',
}
function targetModeLabel(mode?: string | null): string {
  if (mode === 'simulate') return 'simulate'
  if (mode === 'observe')  return 'observe'
  if (mode === 'secure')   return 'secure'
  return mode ?? '—'
}

// États run actifs (polling fréquent 2 s) vs terminaux (polling lent 10 s)
const ACTIVE_STATUSES = new Set<RunStatus>(['PENDING', 'ADAPTER_READY', 'RUNNING'])

// ── Composant principal ────────────────────────────────────────────────────────

export default function Campaigns() {
  const { t } = useTranslation(['ui', 'domains', 'errors'])
  const [createError, setCreateError] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [checkedScenarios, setCheckedScenarios] = useState<Set<string>>(new Set())
  const [runsPerCampaign, setRunsPerCampaign] = useState<Record<string, Run[]>>({})
  const [registeredAdapter, setRegisteredAdapter] = useState<{ id: string; name: string; version?: string; adapterType: string } | null>(null)
  const sessionId = getOrCreateSessionId()
  const [formExecutionPath, setFormExecutionPath] = useState('A')
  const [formTargetMode, setFormTargetMode] = useState('simulate')

  // ── Campagnes : polling adaptatif (usePolling) ────────────────────────────
  const [campaignsData, setCampaignsData] = useState<CampaignListResponse | null>(
    IS_SIMULATED
      ? { items: simulatedCampaigns.items as unknown as Campaign[], total: simulatedCampaigns.items.length }
      : null,
  )
  const [campaignsLoading, setCampaignsLoading] = useState(!IS_SIMULATED)
  const [campaignsError, setCampaignsError] = useState<string | null>(null)
  const hasCampaignsDataRef = useRef(IS_SIMULATED)

  const handleCampaignsData = useCallback(
    (data: CampaignListResponse) => {
      setCampaignsLoading(false)
      hasCampaignsDataRef.current = true
      setCampaignsData(data)
      // Rafraîchit les runs des campagnes de la session
      data.items
        .filter((c) => c.description === sessionId)
        .forEach((c) => {
          apiFetch<{ items: Run[] }>(`/api/campaigns/${c.id}/runs?limit=20`)
            .then((d) => setRunsPerCampaign((prev) => ({ ...prev, [c.id]: d.items })))
            .catch(() => {/* conserve les dernières données connues */})
        })
    },
    [sessionId],
  )

  const handleCampaignsError = useCallback((err: Error) => {
    setCampaignsLoading(false)
    // N'écrase pas de bonnes données avec une erreur transitoire
    if (!hasCampaignsDataRef.current) setCampaignsError(err.message)
  }, [])

  const allCampaigns = campaignsData?.items ?? []
  const campaigns = allCampaigns.filter((c) => c.description === sessionId)
  const hasActiveRuns = campaigns.some((c) =>
    runsPerCampaign[c.id]?.some((r) => ACTIVE_STATUSES.has(r.status)),
  )

  const { pollingStatus, backoffDelay, lastRefresh } = usePolling<CampaignListResponse>({
    url: '/api/campaigns?limit=100',
    isRunning: hasActiveRuns,
    enabled: !IS_SIMULATED,
    onData: handleCampaignsData,
    onError: handleCampaignsError,
  })

  // En mode simulated, initialise les runs depuis les fixtures embarquées
  useEffect(() => {
    if (!IS_SIMULATED) return
    const sim: Record<string, Run[]> = {}
    simulatedCampaigns.items.forEach((c) => {
      sim[c.id] = (c.runs as unknown as Run[]) ?? []
    })
    setRunsPerCampaign(sim)
  }, [])

  const scenariosState = useData<ScenarioListResponse>(
    '/api/scenarios',
    {
      items: simulatedScenarios.items as unknown as ScenarioListResponse['items'],
      total: simulatedScenarios.items.length,
    },
  )

  const adaptersState = useData<AdapterListResponse>(
    '/api/adapters',
    {
      items: [
        { id: simulatedAdapters.active.id, name: simulatedAdapters.active.name, version: simulatedAdapters.active.version, adapterType: 'modsecurity-crs' },
      ],
      total: 1,
    },
  )

  const validatedScenarios = scenariosState.status === 'ok'
    ? scenariosState.data.items.filter((s) => s.validated)
    : []
  const adapters = registeredAdapter
    ? [registeredAdapter]
    : adaptersState.status === 'ok' ? adaptersState.data.items : []

  // Pré-sélectionner tous les scénarios validés à l'ouverture du formulaire
  useEffect(() => {
    if (showForm && validatedScenarios.length > 0) {
      setCheckedScenarios(new Set(validatedScenarios.map((s) => s.id)))
    }
  }, [showForm, validatedScenarios.length])

  // Corpus groupé par classification
  const groupedScenarios = CLASSIFICATION_ORDER
    .map((cls) => ({
      cls,
      label: CLASSIFICATION_LABELS[cls] ?? cls,
      scenarios: validatedScenarios.filter((s) => s.classification === cls),
    }))
    .filter((g) => g.scenarios.length > 0)

  function toggleAll(select: boolean) {
    setCheckedScenarios(select ? new Set(validatedScenarios.map((s) => s.id)) : new Set())
  }

  async function handleCreateCampaign(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setCreateError(null)

    const scenarioIds = Array.from(checkedScenarios)

    // Vérifie que tous les scénarios sont validés D-32
    if (scenariosState.status === 'ok') {
      const allValidated = scenarioIds.every((id) =>
        scenariosState.data.items.find((s) => s.id === id)?.validated,
      )
      if (!allValidated) {
        setCreateError(t('errors:scenario_not_validated'))
        return
      }
    }

    const form = e.currentTarget
    const data = new FormData(form)
    const name = data.get('name') as string
    const adapterId = data.get('adapter') as string
    const adapter = adapters.find((a) => a.id === adapterId)

    if (!adapter) {
      setCreateError('Moteur WAF introuvable.')
      return
    }

    try {
      // Étape 1 : créer la campagne (description = sessionId pour isolation multi-apprenants)
      const campaign = await apiFetch<{ id: string }>('/api/campaigns/v2', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, description: sessionId }),
      })

      // Étape 2 : créer l'expérience avec un run pour l'adapter sélectionné
      const experiment = await apiFetch<{ id: string }>('/api/experiments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name,
          campaignId: campaign.id,
          runs: [{ adapterType: adapter.adapterType, executionPath: formExecutionPath, targetMode: formTargetMode }],
        }),
      })

      // Étape 3 : démarrer l'expérience
      await apiFetch(`/api/experiments/${experiment.id}/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      })

      // Ajout optimiste : la campagne apparaît immédiatement, le polling corrige dans 2 s
      const newCampaign: Campaign = {
        id: campaign.id,
        name,
        description: sessionId,
        status: 'RUNNING',
        createdAt: new Date().toISOString(),
      }
      setCampaignsData((prev) =>
        prev
          ? { ...prev, items: [newCampaign, ...prev.items], total: prev.total + 1 }
          : { items: [newCampaign], total: 1 },
      )
      // Charge les runs immédiatement pour activer le polling fréquent (2 s)
      apiFetch<{ items: Run[] }>(`/api/campaigns/${campaign.id}/runs?limit=20`)
        .then((d) => setRunsPerCampaign((prev) => ({ ...prev, [campaign.id]: d.items })))
        .catch(() => {})
      setShowForm(false)
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : t('errors:unknown'))
    }
  }

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title={t('campaigns.title', { ns: 'ui' })}
        subtitle={t('campaigns.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Lance et suit les exécutions de test WAF.',
        })}
        action={
          <div className="flex items-center gap-4">
            {!IS_SIMULATED && (
              <PollingIndicator
                pollingStatus={pollingStatus}
                backoffDelay={backoffDelay}
                lastRefresh={lastRefresh}
              />
            )}
            <button
              className="flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
              onClick={() => { setShowForm((v) => !v); setCreateError(null) }}
              data-testid="toggle-create-form"
            >
              {showForm ? <X size={13} aria-hidden="true" /> : <Plus size={13} aria-hidden="true" />}
              {t('campaigns.new_campaign', { ns: 'ui' })}
            </button>
          </div>
        }
      />

      <div className="p-6 space-y-5">
        {/* ── Formulaire de création ───────────────────────────────────────── */}
        {showForm && (
          <Panel title={t('campaigns.new_campaign', { ns: 'ui' })}>
            <form onSubmit={handleCreateCampaign} className="space-y-4" data-testid="create-campaign-form">
              {/* Nom */}
              <div>
                <label className="block text-xs font-medium text-[var(--color-text-secondary)] mb-1" htmlFor="camp-name">
                  Nom
                </label>
                <input
                  id="camp-name"
                  name="name"
                  type="text"
                  required
                  className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-accent)] focus:outline-none"
                  data-testid="field-campaign-name"
                />
              </div>

              {/* Moteur WAF */}
              <div>
                <label className="block text-xs font-medium text-[var(--color-text-secondary)] mb-1" htmlFor="camp-adapter">
                  Moteur WAF
                </label>
                {adapters.length === 0 ? (
                  <AdapterRegister onRegistered={setRegisteredAdapter} />
                ) : (
                  <select
                    id="camp-adapter"
                    name="adapter"
                    required
                    className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-accent)] focus:outline-none"
                    data-testid="field-adapter"
                  >
                    {adapters.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name}{a.version ? ` ${a.version}` : ''}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              {/* Application cible — info statique */}
              <div className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs text-[var(--color-text-secondary)]">
                <span className="font-medium text-[var(--color-text-primary)]">Application cible :</span>{' '}
                playground-target · modules HTTP, SQL, XSS, Fichiers, Commandes
              </div>

              {/* Chemin expérimental */}
              <div>
                <label className="block text-xs font-medium text-[var(--color-text-secondary)] mb-1">
                  Chemin expérimental
                </label>
                <div className="space-y-1.5">
                  {[
                    { value: 'A', label: 'A — WAF actif', desc: 'Runner → WAF → Cible. Le WAF inspecte et peut bloquer.' },
                    { value: 'B', label: 'B — WAF transparent', desc: 'Runner → WAF passthrough → Cible. Proxy pur, aucune règle appliquée.' },
                    { value: 'C', label: 'C — Baseline directe', desc: 'Runner → Cible. Aucun proxy. Référence pour mesurer l\'effet net du WAF.' },
                  ].map(({ value, label, desc }) => (
                    <label key={value} className="flex items-start gap-2 cursor-pointer">
                      <input
                        type="radio"
                        name="executionPath"
                        value={value}
                        checked={formExecutionPath === value}
                        onChange={() => setFormExecutionPath(value)}
                        className="mt-0.5 shrink-0 accent-[var(--color-accent)]"
                      />
                      <span>
                        <span className="text-sm text-[var(--color-text-primary)] font-medium">{label}</span>
                        <span className="ml-1 text-xs text-[var(--color-text-secondary)]">{desc}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </div>

              {/* Mode de la cible */}
              <div>
                <label className="block text-xs font-medium text-[var(--color-text-secondary)] mb-1" htmlFor="camp-target-mode">
                  Mode de la cible
                </label>
                <select
                  id="camp-target-mode"
                  value={formTargetMode}
                  onChange={(e) => setFormTargetMode(e.target.value)}
                  className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-accent)] focus:outline-none"
                >
                  <option value="simulate">simulate — effets fictifs déterministes, aucune exécution réelle</option>
                  <option value="observe">observe — enregistre la requête brute, aucun effet</option>
                  <option value="secure">secure — l'application valide et rejette les payloads malveillants</option>
                </select>
              </div>

              {/* Corpus — scénarios validés D-32, groupés par classification, tous présélectionnés */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-xs font-medium text-[var(--color-text-secondary)]">
                    {t('campaigns.corpus', { ns: 'ui' })}
                  </label>
                  {validatedScenarios.length > 0 && (
                    <div className="flex gap-3">
                      <button
                        type="button"
                        className="text-xs text-[var(--color-accent)] hover:underline"
                        onClick={() => toggleAll(true)}
                        data-testid="select-all-scenarios"
                      >
                        Tout sélectionner
                      </button>
                      <button
                        type="button"
                        className="text-xs text-[var(--color-text-secondary)] hover:underline"
                        onClick={() => toggleAll(false)}
                        data-testid="deselect-all-scenarios"
                      >
                        Tout désélectionner
                      </button>
                    </div>
                  )}
                </div>

                {validatedScenarios.length === 0 ? (
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('common.empty_state', { ns: 'ui' })}
                  </p>
                ) : (
                  <div className="space-y-3" data-testid="scenario-checkboxes">
                    {groupedScenarios.map(({ cls, label, scenarios }) => (
                      <div key={cls}>
                        <p className={`text-xs font-semibold mb-1.5 ${CLASSIFICATION_COLORS[cls] ?? 'text-gray-400'}`}>
                          {label} ({scenarios.length})
                        </p>
                        <ul className="space-y-1.5 pl-1">
                          {scenarios.map((s) => (
                            <li key={s.id} className="flex items-start gap-2">
                              <input
                                type="checkbox"
                                id={`scen-${s.id}`}
                                name="scenarios"
                                value={s.id}
                                checked={checkedScenarios.has(s.id)}
                                onChange={(e) => {
                                  const next = new Set(checkedScenarios)
                                  if (e.target.checked) next.add(s.id)
                                  else next.delete(s.id)
                                  setCheckedScenarios(next)
                                }}
                                className="accent-[var(--color-accent)] mt-0.5 shrink-0"
                                data-testid={`scenario-checkbox-${s.id}`}
                              />
                              <label htmlFor={`scen-${s.id}`} className="text-sm text-[var(--color-text-primary)] cursor-pointer leading-snug">
                                <span className="font-mono text-xs text-[var(--color-text-secondary)]">{s.id}</span>
                                {s.description && (
                                  <span className="ml-1 text-xs text-[var(--color-text-secondary)]">— {s.description}</span>
                                )}
                              </label>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Erreur de création */}
              {createError && (
                <p
                  role="alert"
                  className="text-xs text-[var(--color-sev-critical)]"
                  data-testid="create-error"
                >
                  {createError}
                </p>
              )}

              <div className="flex gap-2">
                <button
                  type="submit"
                  className="rounded-md bg-[var(--color-action)] px-3 py-1.5 text-xs font-medium text-white disabled:opacity-40 disabled:cursor-not-allowed"
                  data-testid="submit-create-campaign"
                  disabled={adapters.length === 0}
                  aria-disabled={adapters.length === 0}
                >
                  {t('common.create', { ns: 'ui' })}
                </button>
                <button
                  type="button"
                  className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
                  onClick={() => { setShowForm(false); setCreateError(null) }}
                >
                  {t('common.cancel', { ns: 'ui' })}
                </button>
              </div>
            </form>
          </Panel>
        )}

        {/* ── Liste des campagnes ───────────────────────────────────────── */}
        {campaignsLoading ? (
          <div className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" />
        ) : campaignsError !== null ? (
          <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]">
            {campaignsError}
          </div>
        ) : campaigns.length === 0 ? (
          <Panel>
            <p className="text-sm text-[var(--color-text-secondary)]" data-testid="empty-campaigns">
              Aucune campagne dans cette session. Créez votre première campagne ci-dessus.
            </p>
          </Panel>
        ) : (
          <ul className="space-y-3" data-testid="campaign-list">
            {campaigns.map((campaign) => {
              const runs = runsPerCampaign[campaign.id]
              const hasActiveRun = runs?.some((r) => ACTIVE_STATUSES.has(r.status))
              return (
                <li
                  key={campaign.id}
                  className="rounded-lg border border-[var(--color-border)] bg-panel-surface"
                  data-testid={`campaign-${campaign.id}`}
                >
                  {/* En-tête campagne */}
                  <div className="flex items-center justify-between gap-4 px-4 py-3">
                    <div className="min-w-0">
                      <p className="font-semibold text-sm text-[var(--color-text-primary)] truncate">
                        {campaign.name}
                      </p>
                      {campaign.createdAt && !isNaN(new Date(campaign.createdAt).getTime()) && (
                        <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">
                          {new Date(campaign.createdAt).toLocaleString()}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      {hasActiveRun && (
                        <Link
                          to={`/monitor?campaign=${campaign.id}`}
                          className="text-xs font-medium text-[var(--color-accent)] hover:underline"
                          data-testid={`live-monitor-link-${campaign.id}`}
                        >
                          Suivi en direct →
                        </Link>
                      )}
                      <RunStatusBadge status={campaign.status as RunStatus} />
                    </div>
                  </div>

                  {/* Runs */}
                  {runs === undefined && (
                    <div className="border-t border-[var(--color-border)] px-4 py-2">
                      <div className="h-4 w-32 animate-pulse rounded bg-[var(--color-bg-elevated)]" />
                    </div>
                  )}
                  {runs && runs.length > 0 && (
                    <ul className="border-t border-[var(--color-border)] divide-y divide-[var(--color-border)]">
                      {runs.map((run) => (
                        <li
                          key={run.id}
                          className="flex items-center gap-3 px-4 py-2.5 text-xs"
                          data-testid={`run-${run.id}`}
                        >
                          <span className="text-[var(--color-text-secondary)] shrink-0">
                            {wafLabel(run.adapterType)}
                          </span>
                          {run.executionPath && (
                            <span className="rounded-full border border-[var(--color-border)] px-2 py-0.5 text-xs text-[var(--color-text-secondary)] shrink-0">
                              {pathLabel(run.executionPath)}
                            </span>
                          )}
                          {run.targetMode && (
                            <span className={`rounded-full border px-2 py-0.5 text-xs shrink-0 ${TARGET_MODE_STYLES[run.targetMode] ?? 'border-gray-700/60 text-gray-400'}`}>
                              {targetModeLabel(run.targetMode)}
                            </span>
                          )}
                          <RunStatusBadge status={run.status} />
                          {run.status === 'ADAPTER_READY' && <AdapterReadyInstruction />}
                          <div className="ml-auto flex items-center gap-3">
                            {(run.data_completeness || run.dataCompleteness) && (
                              <span className="text-[var(--color-text-secondary)]" data-testid={`data-completeness-${run.id}`}>
                                {formatCompleteness(
                                  (run.data_completeness || run.dataCompleteness) as string,
                                  t as (key: string, opts?: object) => string,
                                )}
                              </span>
                            )}
                            {run.status === 'COMPLETED' && (
                              <Link
                                to={`/benchmark?run=${run.id}`}
                                className="font-medium text-[var(--color-accent)] hover:underline"
                                data-testid={`results-link-${run.id}`}
                              >
                                Résultats →
                              </Link>
                            )}
                            {(run.status === 'CANCELLED' || run.status === 'INTERRUPTED') && (
                              <Link
                                to={`/monitor?run=${run.id}`}
                                className="underline text-[var(--color-text-secondary)] hover:text-[var(--color-accent)]"
                                data-testid={`partial-results-link-${run.id}`}
                              >
                                {t('campaigns.partial_results', { ns: 'ui' })}
                              </Link>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </main>
  )
}

// ── RunStatusBadge ─────────────────────────────────────────────────────────────

function RunStatusBadge({ status }: { status: string }) {
  const { t } = useTranslation('domains')

  const config: Record<string, { key: string; cls: string }> = {
    PENDING: { key: 'waf.run_pending', cls: 'border-gray-700/60 text-gray-400' },
    ADAPTER_READY: { key: 'waf.run_adapter_ready', cls: 'border-yellow-700/60 text-yellow-400' },
    RUNNING: { key: 'waf.run_running', cls: 'border-blue-700/60 text-blue-400' },
    COMPLETED: { key: 'waf.run_completed', cls: 'border-green-700/60 text-green-400' },
    FAILED: { key: 'waf.run_failed', cls: 'border-red-700/60 text-red-400' },
    INTERRUPTED: { key: 'waf.run_interrupted', cls: 'border-orange-700/60 text-orange-400' },
    CANCELLED: { key: 'waf.run_cancelled', cls: 'border-gray-700/60 text-gray-500' },
  }

  const cfg = config[status] ?? { key: 'waf.run_pending', cls: 'border-gray-700/60 text-gray-400' }

  return (
    <span
      className={`rounded-full border px-2 py-0.5 text-xs ${cfg.cls}`}
      data-testid={`status-badge-${status}`}
    >
      {t(cfg.key)}
    </span>
  )
}

// ── AdapterReadyInstruction ────────────────────────────────────────────────────

function AdapterReadyInstruction() {
  const { t } = useTranslation('ui')
  return (
    <span
      className="flex items-center gap-1 text-xs text-yellow-400"
      data-testid="adapter-ready-cli-instruction"
    >
      <Terminal size={12} aria-hidden="true" />
      {t('campaigns.adapter_ready_instruction')}
    </span>
  )
}

// ── AdapterRegister ────────────────────────────────────────────────────────────

const ADAPTER_ENGINES = [
  { label: 'ModSecurity CRS', adapterType: 'modsecurity-crs' },
  { label: 'Coraza CRS', adapterType: 'coraza-crs' },
]

function AdapterRegister({
  onRegistered,
}: {
  onRegistered: (a: { id: string; name: string; version?: string; adapterType: string }) => void
}) {
  const [loading, setLoading] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function register(adapterType: string, label: string) {
    setLoading(adapterType)
    setError(null)
    try {
      const adapter = await apiFetch<{ id: string; name: string; adapterType: string }>(
        '/api/adapters',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: label, adapterType, contractVersion: '1.0' }),
        },
      )
      onRegistered(adapter)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur')
    } finally {
      setLoading(null)
    }
  }

  return (
    <div
      className="rounded-md border border-amber-700/60 bg-amber-950/20 p-3 space-y-3"
      data-testid="adapter-empty-message"
    >
      <div className="flex items-center gap-2">
        <AlertCircle size={14} className="text-amber-400 shrink-0" aria-hidden="true" />
        <p className="text-xs font-medium text-amber-300">Aucun moteur WAF enregistré</p>
      </div>
      <p className="text-xs text-[var(--color-text-secondary)]">
        Enregistrez le moteur démarré avec{' '}
        <code className="font-mono">./start-v1.sh</code>.
      </p>
      <div className="flex gap-2">
        {ADAPTER_ENGINES.map(({ label, adapterType }) => (
          <button
            key={adapterType}
            type="button"
            onClick={() => register(adapterType, label)}
            disabled={loading !== null}
            className="rounded-md border border-amber-700/60 px-3 py-1.5 text-xs font-medium text-amber-300 hover:bg-amber-950/40 disabled:opacity-50"
          >
            {loading === adapterType ? '…' : label}
          </button>
        ))}
      </div>
      {error && <p className="text-xs text-[var(--color-sev-critical)]">{error}</p>}
    </div>
  )
}
