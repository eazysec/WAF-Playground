// src/frontend/src/routes/Adapters.tsx — Moteur WAF (F76)
// Sélection du moteur WAF depuis le dashboard + catalogue des scénarios.

import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Server, List, Loader2 } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { usePolling } from '@/hooks/usePolling'
import { IS_SIMULATED, ApiResponseError } from '@/lib/dataProvider'
import { simulatedAdapters, simulatedScenarios } from '@/fixtures/index'
import { EmptyState } from '@/components/app/EmptyState'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'

// ── Types ─────────────────────────────────────────────────────────────────────

interface Adapter {
  id: string
  name: string
  adapterType: string
  version?: string
  mode?: string
  capabilities?: string[]
  isActive?: boolean
  switchRequested?: boolean
  switchEngaged?: boolean
  switchFailed?: boolean
}

interface AdapterListResponse {
  items: Adapter[]
  total: number
}

interface Scenario {
  id: string
  name: string
  classification: 'malicious' | 'benign' | 'ambiguous' | 'unknown'
  validated: boolean
  description?: string
}

interface ScenarioListResponse {
  items: Scenario[]
  total: number
}

// ── Composant principal ───────────────────────────────────────────────────────

export default function WafEngine() {
  const { t } = useTranslation(['ui', 'domains'])
  const [adapters, setAdapters] = useState<AdapterListResponse | null>(null)
  const [switchLoading, setSwitchLoading] = useState<string | null>(null)
  const [switchError, setSwithError] = useState<string | null>(null)

  // Polling adaptatif : 2s pendant ENGAGING, 10s sinon
  const anyEngaging = adapters?.items.some(a => a.switchEngaged) ?? false

  usePolling<AdapterListResponse>({
    url: '/api/adapters',
    isRunning: anyEngaging,
    enabled: !IS_SIMULATED,
    onData: setAdapters,
  })

  // Données simulées en mode demo
  const adaptersState = useData<AdapterListResponse>(
    '/api/adapters',
    {
      items: [
        {
          ...simulatedAdapters.active,
          adapterType: 'modsecurity-crs',
          isActive: true,
          switchRequested: false,
          switchEngaged: false,
          switchFailed: false,
          capabilities: [...simulatedAdapters.active.capabilities],
        },
        ...simulatedAdapters.available.slice(1).map(a => ({
          ...a,
          isActive: false,
          switchRequested: false,
          switchEngaged: false,
          switchFailed: false,
        })),
      ],
      total: simulatedAdapters.available.length,
    },
  )

  // En mode réel, utiliser les données du polling ; sinon les données simulées
  const displayAdapters = IS_SIMULATED
    ? (adaptersState.status === 'ok' ? adaptersState.data : null)
    : adapters

  const scenariosState = useData<ScenarioListResponse>(
    '/api/scenarios',
    {
      items: simulatedScenarios.items as unknown as Scenario[],
      total: simulatedScenarios.items.length,
    },
  )

  const scenarios = scenariosState.status === 'ok' ? scenariosState.data : null
  const hasAdapters = (displayAdapters?.items.length ?? 0) > 0
  const activeAdapter = displayAdapters?.items.find(a => a.isActive) ?? displayAdapters?.items[0] ?? null
  const otherAdapters = displayAdapters?.items.filter(a => !a.isActive) ?? []
  const validatedCount = scenarios?.items.filter(s => s.validated).length ?? 0

  const anyFailed = displayAdapters?.items.some(a => a.switchFailed) ?? false
  const anyRequested = displayAdapters?.items.some(a => a.switchRequested) ?? false

  const handleSwitch = useCallback(async (adapterType: string) => {
    if (IS_SIMULATED) return
    setSwitchLoading(adapterType)
    setSwithError(null)
    try {
      const res = await fetch('/api/adapters/switch-request', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ adapterType }),
      })
      if (!res.ok && res.status !== 204) {
        const data = await res.json().catch(() => ({}))
        setSwithError(t('adapters.switch_error', { status: res.status }))
        console.error('switch-request error', data)
      }
      // Forcer un refresh de la liste
      const listRes = await fetch('/api/adapters')
      if (listRes.ok) {
        const data = await listRes.json()
        setAdapters(data)
      }
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setSwithError(t('adapters.switch_error', { status: err.status }))
      } else {
        setSwithError(t('errors:unknown'))
      }
    } finally {
      setSwitchLoading(null)
    }
  }, [t])

  return (
    <main className="flex-1 flex flex-col min-h-0">
      <PageHeader
        title={t('adapters.page_title', { ns: 'ui' })}
        subtitle={t('adapters.page_subtitle', { ns: 'ui' })}
      />

      <div className="p-6">
        <GridLayout cols="asymLeft">

          {/* ── Moteur WAF ──────────────────────────────────────────────── */}
          <Panel title={t('adapters.active_engine', { ns: 'ui' })}>

            {!hasAdapters ? (
              <EmptyState
                icon={Server}
                title={t('waf.no_adapter_registered', { ns: 'domains', defaultValue: 'Aucun adaptateur enregistré' })}
                description="Utilisez POST /api/adapters pour inscrire le moteur WAF au catalogue."
                data-testid="no-adapter-registered"
              />
            ) : activeAdapter ? (
              <div data-testid="active-adapter">
                {/* État global */}
                {anyFailed && (
                  <div className="mb-3 rounded-md border border-red-700/50 bg-red-950/30 px-3 py-2 text-xs text-red-400">
                    {t('adapters.failed_desc', { ns: 'ui' })}
                  </div>
                )}
                {anyEngaging && !anyFailed && (
                  <div className="mb-3 flex items-center gap-2 rounded-md border border-yellow-700/50 bg-yellow-950/20 px-3 py-2 text-xs text-yellow-400">
                    <Loader2 size={12} className="animate-spin shrink-0" />
                    {t('adapters.engaging_desc', { ns: 'ui' })}
                  </div>
                )}
                {anyRequested && !anyEngaging && !anyFailed && (
                  <div className="mb-3 rounded-md border border-blue-700/50 bg-blue-950/20 px-3 py-2 text-xs text-blue-400">
                    {t('adapters.switch_pending_desc', { ns: 'ui' })}
                  </div>
                )}

                {/* Adaptateur actif */}
                <div className="flex items-start gap-3">
                  <div className="mt-0.5 shrink-0 rounded-md bg-[var(--color-bg-elevated)] p-2">
                    <Server size={18} className="text-[var(--color-accent)]" aria-hidden="true" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <p className="font-semibold text-sm text-[var(--color-text-primary)]">
                        <span data-testid="adapter-name">{activeAdapter.name}</span>
                        {activeAdapter.version && (
                          <span className="ml-2 font-normal text-[var(--color-text-secondary)]">
                            {'\u00A0'}v{activeAdapter.version}
                          </span>
                        )}
                      </p>
                      <EngineStateBadge adapter={activeAdapter} />
                    </div>
                    {activeAdapter.mode && (
                      <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">
                        {activeAdapter.mode}
                      </p>
                    )}
                  </div>
                </div>

                {activeAdapter.capabilities && activeAdapter.capabilities.length > 0 && (
                  <div className="mt-4" data-testid="adapter-capabilities">
                    <p className="mb-1.5 text-xs font-semibold uppercase tracking-widest text-[var(--color-text-secondary)]">
                      {t('waf.capabilities', { ns: 'domains' })}
                    </p>
                    <ul className="flex flex-wrap gap-2">
                      {activeAdapter.capabilities.map((cap) => (
                        <li
                          key={cap}
                          className="rounded-full border border-[var(--color-border)] px-2.5 py-0.5 text-xs text-[var(--color-text-secondary)]"
                        >
                          {cap}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Autres moteurs disponibles */}
                {otherAdapters.length > 0 && (
                  <div className="mt-5">
                    <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-[var(--color-text-secondary)]">
                      {t('adapters.other_engines', { ns: 'ui' })}
                    </p>
                    <ul className="space-y-2">
                      {otherAdapters.map((adapter) => (
                        <EngineItem
                          key={adapter.id}
                          adapter={adapter}
                          anyEngaging={anyEngaging}
                          anyFailed={anyFailed}
                          switchLoading={switchLoading}
                          onSwitch={handleSwitch}
                        />
                      ))}
                    </ul>
                  </div>
                )}

                {switchError && (
                  <p className="mt-3 text-xs text-red-400">{switchError}</p>
                )}
              </div>
            ) : (
              <p className="text-sm text-[var(--color-text-secondary)]">{t('common.unknown', { ns: 'ui' })}</p>
            )}
          </Panel>

          {/* ── Scénarios ───────────────────────────────────────────────── */}
          <Panel
            title={`${t('nav.scenarios', { ns: 'ui' })} — ${validatedCount} validé${validatedCount !== 1 ? 's' : ''}`}
          >
            {scenariosState.status === 'loading' ? (
              <div className="h-32 animate-pulse rounded-md bg-[var(--color-bg-elevated)]" />
            ) : !scenarios || scenarios.items.length === 0 ? (
              <EmptyState icon={List} title={t('common.empty_state', { ns: 'ui' })} />
            ) : (
              <ul className="space-y-1.5" data-testid="scenario-list">
                {scenarios.items.map((scenario) => (
                  <li
                    key={scenario.id}
                    className="flex flex-wrap items-center gap-2 rounded-md border border-[var(--color-border)] px-3 py-2 text-xs"
                    style={{ background: 'var(--color-bg-elevated)' }}
                    data-testid={`scenario-${scenario.id}`}
                  >
                    <span className="font-mono font-medium text-[var(--color-text-primary)]">
                      {scenario.id}
                    </span>
                    <ClassificationBadge classification={scenario.classification} />
                    {scenario.validated ? (
                      <span
                        className="rounded-full border border-green-700/60 px-2 py-0.5 text-xs text-green-400"
                        data-testid={`scenario-validated-${scenario.id}`}
                      >
                        validé
                      </span>
                    ) : (
                      <span
                        className="rounded-full border border-yellow-700/60 px-2 py-0.5 text-xs text-yellow-400"
                        data-testid={`scenario-not-validated-${scenario.id}`}
                      >
                        {t('scenarios.not_validated', { ns: 'domains' })}
                      </span>
                    )}
                    {scenario.classification === 'ambiguous' && (
                      <span
                        className="rounded-full border border-purple-700/60 px-2 py-0.5 text-xs text-purple-400"
                        data-testid={`scenario-ambiguous-badge-${scenario.id}`}
                      >
                        {t('scenarios.outside_matrices', { ns: 'domains' })}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Panel>

        </GridLayout>
      </div>
    </main>
  )
}

// ── Sous-composants ───────────────────────────────────────────────────────────

function EngineStateBadge({ adapter }: { adapter: Adapter }) {
  const { t } = useTranslation('ui')
  if (adapter.switchFailed) {
    return <StateBadge label={t('adapters.status_failed')} color="red" />
  }
  if (adapter.switchEngaged) {
    return <StateBadge label={t('adapters.status_engaging')} color="yellow" animated />
  }
  if (adapter.switchRequested) {
    return <StateBadge label={t('adapters.status_requested')} color="blue" />
  }
  if (adapter.isActive) {
    return <StateBadge label={t('adapters.status_active')} color="green" />
  }
  return null
}

function StateBadge({
  label,
  color,
  animated,
}: {
  label: string
  color: 'green' | 'yellow' | 'red' | 'blue'
  animated?: boolean
}) {
  const colorMap = {
    green: 'border-green-700/60 text-green-400',
    yellow: 'border-yellow-700/60 text-yellow-400',
    red: 'border-red-700/60 text-red-400',
    blue: 'border-blue-700/60 text-blue-400',
  }
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs ${colorMap[color]}`}
    >
      {animated && <Loader2 size={10} className="animate-spin" />}
      {label}
    </span>
  )
}

interface EngineItemProps {
  adapter: Adapter
  anyEngaging: boolean
  anyFailed: boolean
  switchLoading: string | null
  onSwitch: (type: string) => void
}

function EngineItem({ adapter, anyEngaging, anyFailed, switchLoading, onSwitch }: EngineItemProps) {
  const { t } = useTranslation('ui')

  const isDisabled = anyEngaging || anyFailed || switchLoading !== null || IS_SIMULATED

  let tooltip = ''
  if (anyEngaging) tooltip = t('adapters.activate_tooltip_engaging')
  else if (anyFailed) tooltip = t('adapters.activate_tooltip_failed')

  const isThisLoading = switchLoading === adapter.adapterType

  return (
    <li
      className="flex items-center justify-between rounded-md border border-[var(--color-border)] px-3 py-2 text-xs"
      style={{ background: 'var(--color-bg-elevated)' }}
    >
      <div>
        <span className="font-medium text-[var(--color-text-primary)]">{adapter.name}</span>
        {adapter.version && (
          <span className="ml-1 text-[var(--color-text-secondary)]">v{adapter.version}</span>
        )}
      </div>
      <button
        onClick={() => onSwitch(adapter.adapterType)}
        disabled={isDisabled}
        title={tooltip}
        className={[
          'ml-3 rounded px-2.5 py-1 text-xs font-medium transition-colors',
          isDisabled
            ? 'cursor-not-allowed opacity-40 bg-[var(--color-bg-elevated)] border border-[var(--color-border)] text-[var(--color-text-secondary)]'
            : 'bg-[var(--color-accent)] text-white hover:opacity-90 cursor-pointer',
        ].join(' ')}
        data-testid={`activate-btn-${adapter.adapterType}`}
      >
        {isThisLoading ? (
          <Loader2 size={12} className="animate-spin inline" />
        ) : (
          t('adapters.activate_btn')
        )}
      </button>
    </li>
  )
}

function ClassificationBadge({ classification }: { classification: Scenario['classification'] }) {
  const { t } = useTranslation('domains')
  const config = {
    malicious: { key: 'scenarios.classification_malicious', cls: 'border-red-700/60 text-red-400' },
    benign: { key: 'scenarios.classification_benign', cls: 'border-green-700/60 text-green-400' },
    ambiguous: { key: 'scenarios.classification_ambiguous', cls: 'border-purple-700/60 text-purple-400' },
    unknown: { key: 'scenarios.classification_unknown', cls: 'border-gray-700/60 text-gray-400' },
  }[classification]
  return (
    <span className={`rounded-full border px-2 py-0.5 text-xs ${config.cls}`}>
      {t(config.key)}
    </span>
  )
}
