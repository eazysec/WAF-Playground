// src/frontend/src/routes/Adapters.tsx — Lab Management (T-07-C)
// UC couverts : UC-WAF-001, UC-WAF-002, UC-TGT-001, UC-TGT-002, UC-SCN-001 à UC-SCN-003
// Données : GET /api/adapters, GET /api/scenarios
//
// D-36 obligatoire : 0 bouton de bascule d'adaptateur dans le DOM. Absent, pas désactivé.

import { useTranslation } from 'react-i18next'
import { Terminal } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { simulatedAdapters, simulatedScenarios } from '@/fixtures/index'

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

  return (
    <main className="flex-1 p-6 space-y-8">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('nav.lab_management', { ns: 'ui' })}
      </h1>

      {/* ── Adaptateurs WAF ────────────────────────────────────────────────── */}
      <section aria-label={t('waf.adapter_active', { ns: 'domains' })}>
        <h2 className="mb-3 text-sm font-semibold text-[var(--color-text-primary)]">
          {t('waf.adapter_active', { ns: 'domains' })}
        </h2>

        {/* NOTE D-36 : aucun bouton de bascule dans ce DOM — absent (pas désactivé) */}

        {adaptersState.status === 'loading' ? (
          <div className="h-20 animate-pulse rounded-md bg-[var(--color-bg-elevated)]" />
        ) : !hasAdapters ? (
          <p
            className="text-sm text-[var(--color-text-secondary)]"
            data-testid="no-adapter-registered"
          >
            {t('waf.no_adapter_registered', {
              ns: 'domains',
              defaultValue: "Aucun adaptateur enregistré. Utilisez POST /api/adapters pour inscrire le moteur WAF au catalogue.",
            })}
          </p>
        ) : activeAdapter ? (
          <div
            className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-3"
            data-testid="active-adapter"
          >
            <div className="flex items-start justify-between">
              <div>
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
              <div className="mt-3" data-testid="adapter-capabilities">
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-secondary)]">
                  {t('waf.capabilities', { ns: 'domains' })}
                </p>
                <ul className="mt-1 flex flex-wrap gap-2">
                  {activeAdapter.capabilities.map((cap) => (
                    <li
                      key={cap}
                      className="rounded-full border border-[var(--color-border)] px-2 py-0.5 text-xs text-[var(--color-text-secondary)]"
                    >
                      {cap}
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
          className="mt-3 flex items-start gap-2 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-2 text-xs text-[var(--color-text-secondary)]"
          data-testid="adapter-switch-cli-only"
        >
          <Terminal size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
          <span>{t('errors:adapter_switch_ui_forbidden')}</span>
        </div>

        {adapters && adapters.items.length > 1 && (
          <div className="mt-4">
            <p className="mb-2 text-xs font-medium uppercase tracking-wide text-[var(--color-text-secondary)]">
              {t('waf.adapter_available', { ns: 'domains' })}
            </p>
            <ul className="space-y-1">
              {adapters.items.slice(1).map((adapter) => (
                <li
                  key={adapter.id}
                  className="flex items-center justify-between rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-2 text-xs"
                >
                  <span className="text-[var(--color-text-secondary)]">{adapter.name}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {/* ── Scénarios ──────────────────────────────────────────────────────── */}
      <section aria-label={t('nav.scenarios', { ns: 'ui' })}>
        <h2 className="mb-3 text-sm font-semibold text-[var(--color-text-primary)]">
          {t('nav.scenarios', { ns: 'ui' })}
        </h2>

        {scenariosState.status === 'loading' ? (
          <div className="h-32 animate-pulse rounded-md bg-[var(--color-bg-elevated)]" />
        ) : !scenarios || scenarios.items.length === 0 ? (
          <p className="text-sm text-[var(--color-text-secondary)]">{t('common.empty_state', { ns: 'ui' })}</p>
        ) : (
          <ul className="space-y-1" data-testid="scenario-list">
            {scenarios.items.map((scenario) => (
              <li
                key={scenario.id}
                className="flex flex-wrap items-center gap-2 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-2 text-xs"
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
      </section>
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
