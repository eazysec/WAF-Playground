// src/frontend/src/routes/Campaigns.tsx — Campagnes (T-07-D)
// UC couverts : UC-CAMP-001 à UC-CAMP-006
// États run : PENDING, ADAPTER_READY, RUNNING, COMPLETED, FAILED, INTERRUPTED, CANCELLED
// D-32 : seuls les scénarios validés sont acceptés dans un corpus — erreur explicite sinon.
// D-36 : ADAPTER_READY → instruction CLI affichée, 0 bouton de bascule.

import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Terminal, Plus, X, AlertCircle, Copy, Check } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { simulatedCampaigns, simulatedScenarios, simulatedAdapters, simulatedHealth } from '@/fixtures/index'
import { apiFetch } from '@/lib/dataProvider'
import { formatCompleteness } from '@/lib/formatCompleteness'
import { BlockingBanner } from '@/components/app/BlockingBanner'
import { computeWatchdogState } from '@/components/app/WatchdogStatus'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'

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
  adapter: string
  status: RunStatus
  metrics?: {
    recall_det: number | null
    fpr_det: number | null
    na_reason: string | null
  }
  data_completeness?: string
}

interface Campaign {
  id: string
  name: string
  status: string
  created_at: string
  runs: Run[]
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
  items: Array<{ id: string; name: string; version?: string }>
  total: number
}

interface HealthResponse {
  watchdog?: { status: string; last_heartbeat?: string | null }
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

// ── Composant principal ────────────────────────────────────────────────────────

export default function Campaigns() {
  const { t } = useTranslation(['ui', 'domains', 'errors'])
  const [createError, setCreateError] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [checkedScenarios, setCheckedScenarios] = useState<Set<string>>(new Set())

  const campaignsState = useData<CampaignListResponse>(
    '/api/campaigns',
    {
      items: simulatedCampaigns.items as unknown as Campaign[],
      total: simulatedCampaigns.items.length,
    },
  )

  const scenariosState = useData<ScenarioListResponse>(
    '/api/scenarios',
    {
      items: simulatedScenarios.items as unknown as ScenarioListResponse['items'],
      total: simulatedScenarios.items.length,
    },
  )

  const healthState = useData<HealthResponse>(
    '/api/health',
    simulatedHealth as unknown as HealthResponse,
  )

  const adaptersState = useData<AdapterListResponse>(
    '/api/adapters',
    {
      items: [
        { id: simulatedAdapters.active.id, name: simulatedAdapters.active.name, version: simulatedAdapters.active.version },
      ],
      total: 1,
    },
  )

  const campaigns = campaignsState.status === 'ok' ? campaignsState.data.items : []
  const validatedScenarios = scenariosState.status === 'ok'
    ? scenariosState.data.items.filter((s) => s.validated)
    : []
  const adapters = adaptersState.status === 'ok' ? adaptersState.data.items : []

  // Pré-sélectionner tous les scénarios validés à l'ouverture du formulaire
  useEffect(() => {
    if (showForm && validatedScenarios.length > 0) {
      setCheckedScenarios(new Set(validatedScenarios.map((s) => s.id)))
    }
  }, [showForm, validatedScenarios.length])

  // Garde watchdog : désactive la création de campagne si watchdog non HEALTHY.
  const health = healthState.status === 'ok' ? healthState.data : null
  const watchdogState = computeWatchdogState(
    health?.watchdog?.status ?? 'UNKNOWN',
    health?.watchdog?.last_heartbeat,
  )
  const watchdogBlocking = watchdogState !== 'HEALTHY'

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

    try {
      await apiFetch('/api/campaigns', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: data.get('name'),
          adapter: data.get('adapter'),
          scenario_ids: scenarioIds,
        }),
      })
      setShowForm(false)
      window.location.reload()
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
          <button
            className="flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
            onClick={() => { setShowForm((v) => !v); setCreateError(null) }}
            data-testid="toggle-create-form"
          >
            {showForm ? <X size={13} aria-hidden="true" /> : <Plus size={13} aria-hidden="true" />}
            {t('campaigns.new_campaign', { ns: 'ui' })}
          </button>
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
                  <WafSetupGuide />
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

              {/* Garde watchdog : lancement bloqué si watchdog non HEALTHY */}
              {watchdogBlocking && (
                <BlockingBanner
                  message={`Watchdog ${watchdogState}`}
                />
              )}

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
                  disabled={watchdogBlocking || adapters.length === 0}
                  aria-disabled={watchdogBlocking || adapters.length === 0}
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
        {campaignsState.status === 'loading' ? (
          <div className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" />
        ) : campaignsState.status === 'error' ? (
          <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]">
            {campaignsState.message}
          </div>
        ) : campaigns.length === 0 ? (
          <Panel>
            <p className="text-sm text-[var(--color-text-secondary)]" data-testid="empty-campaigns">
              {t('overview.no_campaigns', { ns: 'ui' })}
            </p>
          </Panel>
        ) : (
          <ul className="grid grid-cols-2 gap-3" data-testid="campaign-list">
            {campaigns.map((campaign) => (
              <li
                key={campaign.id}
                className="rounded-lg border border-[var(--color-border)] px-4 py-3"
                style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
                data-testid={`campaign-${campaign.id}`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-sm text-[var(--color-text-primary)]">
                      {campaign.name}
                    </p>
                    {campaign.created_at && !isNaN(new Date(campaign.created_at).getTime()) && (
                      <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">
                        {new Date(campaign.created_at).toLocaleString()}
                      </p>
                    )}
                  </div>
                  <RunStatusBadge status={campaign.status as RunStatus} />
                </div>

                {/* Runs */}
                {campaign.runs && campaign.runs.length > 0 && (
                  <ul className="mt-3 space-y-1.5">
                    {campaign.runs.map((run, idx) => (
                      <li
                        key={run.id}
                        className="flex flex-wrap items-center gap-2 rounded-md px-2.5 py-1.5 text-xs border border-[var(--color-border)]"
                        style={{ background: 'var(--color-bg-elevated)' }}
                        data-testid={`run-${run.id}`}
                      >
                        <span className="text-[var(--color-text-secondary)]">
                          Run #{idx + 1}{run.adapter ? ` (${run.adapter})` : ''}
                        </span>
                        <RunStatusBadge status={run.status} />

                        {run.status === 'ADAPTER_READY' && (
                          <AdapterReadyInstruction />
                        )}

                        <div className="ml-auto flex items-center gap-2">
                          {run.data_completeness && (
                            <span
                              className="text-xs text-[var(--color-text-secondary)]"
                              data-testid={`data-completeness-${run.id}`}
                            >
                              {t('campaigns.data_completeness', { ns: 'ui', value: formatCompleteness(run.data_completeness, t) })}
                            </span>
                          )}

                          {run.status === 'COMPLETED' && (
                            <Link
                              to={`/benchmark?run=${run.id}`}
                              className="text-xs font-medium text-[var(--color-accent)] hover:underline"
                              data-testid={`results-link-${run.id}`}
                            >
                              Résultats →
                            </Link>
                          )}

                          {(run.status === 'CANCELLED' || run.status === 'INTERRUPTED') && (
                            <Link
                              to={`/monitor?run=${run.id}`}
                              className="text-xs underline text-[var(--color-text-secondary)] hover:text-[var(--color-accent)]"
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

                {/* Lien vers Live Monitor si run actif */}
                {campaign.runs?.some((r) => r.status === 'RUNNING' || r.status === 'ADAPTER_READY') && (
                  <Link
                    to={`/monitor?campaign=${campaign.id}`}
                    className="mt-3 inline-block text-xs text-[var(--color-accent)] hover:underline"
                    data-testid={`live-monitor-link-${campaign.id}`}
                  >
                    {t('nav.live_monitor', { ns: 'ui' })} →
                  </Link>
                )}
              </li>
            ))}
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

// ── WafSetupGuide ──────────────────────────────────────────────────────────────

const WAF_SETUP_STEPS: Array<{ label: string; cmd: string; hint: string }> = [
  {
    label: 'Démarrer la pile WAF',
    cmd: './start-v1.sh',
    hint: 'Depuis le répertoire racine du projet.',
  },
  {
    label: 'Vérifier que le service est actif',
    cmd: './start-v1.sh --action ps',
    hint: 'Le moteur WAF doit afficher l\'état "Up".',
  },
]

function WafSetupGuide() {
  const [copiedStep, setCopiedStep] = useState<number | null>(null)

  async function copyToClipboard(text: string, step: number) {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedStep(step)
      setTimeout(() => setCopiedStep(null), 2000)
    } catch {
      // silent — clipboard API non disponible (contexte non sécurisé)
    }
  }

  return (
    <div
      className="rounded-md border border-amber-700/60 bg-amber-950/20 p-3 space-y-3"
      data-testid="adapter-empty-message"
    >
      <div className="flex items-center gap-2">
        <AlertCircle size={14} className="text-amber-400 shrink-0" aria-hidden="true" />
        <p className="text-xs font-medium text-amber-300">Prérequis : démarrer le moteur WAF</p>
      </div>

      <ol className="space-y-3 list-none pl-0">
        {WAF_SETUP_STEPS.map(({ label, cmd, hint }, i) => (
          <li key={i} className="space-y-1.5">
            <p className="text-xs font-medium text-[var(--color-text-primary)]">
              {i + 1}. {label}
            </p>
            <div className="flex items-center gap-1.5 rounded border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-2.5 py-1.5">
              <code className="flex-1 select-all font-mono text-xs text-[var(--color-text-primary)]">
                {cmd}
              </code>
              <button
                type="button"
                className="shrink-0 text-[var(--color-text-disabled)] transition-colors hover:text-[var(--color-text-primary)]"
                onClick={() => copyToClipboard(cmd, i)}
                aria-label="Copier la commande"
                data-testid={`copy-cmd-${i}`}
              >
                {copiedStep === i
                  ? <Check size={12} className="text-green-400" aria-hidden="true" />
                  : <Copy size={12} aria-hidden="true" />
                }
              </button>
            </div>
            <p className="text-xs text-[var(--color-text-disabled)]">{hint}</p>
          </li>
        ))}

        <li className="space-y-1">
          <p className="text-xs font-medium text-[var(--color-text-primary)]">3. Recharger cette page</p>
          <p className="text-xs text-[var(--color-text-disabled)]">
            Le sélecteur de moteur apparaît dès que le WAF répond.
          </p>
          <button
            type="button"
            className="mt-1 text-xs font-medium text-[var(--color-accent)] hover:underline"
            onClick={() => window.location.reload()}
            data-testid="waf-setup-reload"
          >
            Recharger la page
          </button>
        </li>
      </ol>
    </div>
  )
}
