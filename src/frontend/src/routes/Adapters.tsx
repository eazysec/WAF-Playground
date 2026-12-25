// src/frontend/src/routes/Adapters.tsx — Lab Management (T-07-C)
// UC couverts : UC-WAF-001, UC-WAF-002, UC-TGT-001, UC-TGT-002, UC-SCN-001 à UC-SCN-003
// Données : GET /api/adapters, GET /api/scenarios
//
// D-36 obligatoire : 0 bouton de bascule d'adaptateur dans le DOM. Absent, pas désactivé.

import { useTranslation } from 'react-i18next'
import { Terminal, Server, List } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { simulatedAdapters, simulatedScenarios } from '@/fixtures/index'
import { EmptyState } from '@/components/app/EmptyState'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'

// ── Types ─────────────────────────────────────────────────────────────────────

interface Adapter {
  id: string
  name: string
  version?: string
  mode?: string
  status?: string
  capabilities?: string[]
  isActive?: boolean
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

export default function LabManagement() {
  const { t } = useTranslation(['ui', 'domains'])

  const adaptersState = useData<AdapterListResponse>(
    '/api/adapters',
    {
      items: [
        { ...simulatedAdapters.active, capabilities: [...simulatedAdapters.active.capabilities] },
        ...simulatedAdapters.available.slice(1).map(a => ({ id: a.id, name: a.name })),
      ],
      total: simulatedAdapters.available.length,
    },
  )

  const scenariosState = useData<ScenarioListResponse>(
    '/api/scenarios',
    {
      items: simulatedScenarios.items as unknown as Scenario[],
      total: simulatedScenarios.items.length,
    },
  )

  const adapters = adaptersState.status === 'ok' ? adaptersState.data : null
  const scenarios = scenariosState.status === 'ok' ? scenariosState.data : null

  // Utilise isActive (champ API) pour identifier l'adaptateur actif.
  // items[0] seul serait incorrect si isActive=false sur le premier élément.
  const activeAdapter = adapters?.items.find((a) => a.isActive) ?? adapters?.items[0] ?? null
  const hasAdapters = (adapters?.items.length ?? 0) > 0
  const validatedCount = scenarios?.items.filter(s => s.validated).length ?? 0

  return (
    <main className="flex-1 flex flex-col min-h-0">
      <PageHeader
        title={t('nav.lab_management', { ns: 'ui' })}
        subtitle={t('adapters.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Adaptateur WAF actif et catalogue des scénarios disponibles.',
        })}
      />

      <div className="p-6">
        {/* ── Disposition 2 colonnes (adaptateurs | scénarios) ─────────────── */}
        <GridLayout cols="asymLeft">

          {/* ── Adaptateurs WAF ──────────────────────────────────────────────── */}
          <Panel
            title={t('waf.adapter_active', { ns: 'domains' })}
          >
            {/* NOTE D-36 : aucun bouton de bascule dans ce DOM — absent (pas désactivé) */}

            {adaptersState.status === 'loading' ? (
              <div className="h-20 animate-pulse rounded-md bg-[var(--color-bg-elevated)]" />
            ) : !hasAdapters ? (
              <EmptyState
                icon={Server}
                title={t('waf.no_adapter_registered', { ns: 'domains', defaultValue: 'Aucun adaptateur enregistré' })}
                description="Utilisez POST /api/adapters pour inscrire le moteur WAF au catalogue."
                data-testid="no-adapter-registered"
              />
            ) : activeAdapter ? (
              <div data-testid="active-adapter">
                <div className="flex items-start gap-3">
                  <div className="mt-0.5 shrink-0 rounded-md bg-[var(--color-bg-elevated)] p-2">
                    <Server size={18} className="text-[var(--color-accent)]" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <p className="font-semibold text-sm text-[var(--color-text-primary)]">
                      <span data-testid="adapter-name">{activeAdapter.name}</span>
                      {activeAdapter.version && (
                        <span
                          className="ml-2 font-normal text-[var(--color-text-secondary)]"
                          data-testid="adapter-version"
                        >
                          {/* Espace insécable pour séparer correctement le nom et la version */}
                          {'\u00A0'}v{activeAdapter.version}
                        </span>
                      )}
                    </p>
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

                {adapters && adapters.items.length > 1 && (
                  <div className="mt-5">
                    <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-[var(--color-text-secondary)]">
                      {t('waf.adapter_available', { ns: 'domains' })}
                    </p>
                    <ul className="space-y-1">
                      {adapters.items.slice(1).map((adapter) => (
                        <li
                          key={adapter.id}
                          className="flex items-center rounded-md border border-[var(--color-border)] px-3 py-2 text-xs text-[var(--color-text-secondary)]"
                          style={{ background: 'var(--color-bg-elevated)' }}
                        >
                          {adapter.name}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-[var(--color-text-secondary)]">{t('common.unknown', { ns: 'ui' })}</p>
            )}

            {/* Instruction CLI pour la bascule */}
            <div
              className="mt-4 flex items-start gap-2 rounded-md border border-[var(--color-border)] px-3 py-2.5 text-xs text-[var(--color-text-secondary)]"
              data-testid="adapter-switch-cli-only"
              style={{ background: 'var(--color-bg-elevated)' }}
            >
              <Terminal size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
              <span>{t('errors:adapter_switch_ui_forbidden')}</span>
            </div>
          </Panel>

          {/* ── Scénarios ────────────────────────────────────────────────────── */}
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
                        D-32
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

// ── ClassificationBadge ───────────────────────────────────────────────────────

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
