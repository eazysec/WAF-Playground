// src/frontend/src/routes/Scenarios.tsx — Scénarios (V1)
// En V1, les scénarios sont consultables depuis Adaptateurs (/adapters).
// Une vue dédiée avec filtres et édition est prévue hors périmètre V1.

import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Plug } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { simulatedScenarios } from '@/fixtures/index'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'

interface ScenarioItem {
  id: string
  name: string
  classification: 'malicious' | 'benign' | 'ambiguous' | 'unknown'
  validated: boolean
  description?: string
}

interface ScenarioListResponse {
  items: ScenarioItem[]
  total: number
}

const classConfig: Record<ScenarioItem['classification'], { label: string; cls: string }> = {
  malicious: { label: 'scenarios.classification_malicious', cls: 'border-red-700/60 text-red-400' },
  benign:    { label: 'scenarios.classification_benign',    cls: 'border-green-700/60 text-green-400' },
  ambiguous: { label: 'scenarios.classification_ambiguous', cls: 'border-purple-700/60 text-purple-400' },
  unknown:   { label: 'scenarios.classification_unknown',   cls: 'border-gray-700/60 text-gray-400' },
}

export default function Scenarios() {
  const { t } = useTranslation(['ui', 'domains'])

  const scenariosState = useData<ScenarioListResponse>(
    '/api/scenarios',
    {
      items: simulatedScenarios.items as unknown as ScenarioItem[],
      total: simulatedScenarios.items.length,
    },
  )

  const scenarios = scenariosState.status === 'ok' ? scenariosState.data.items : []
  const validatedCount = scenarios.filter(s => s.validated).length

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title={t('nav.scenarios', { ns: 'ui' })}
        subtitle={t('scenarios.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Catalogue des scénarios disponibles. La gestion complète des scénarios est disponible dans Lab Management.',
        })}
        action={
          <Link
            to="/adapters"
            data-testid="scenarios-adapters-link"
            className="flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
          >
            <Plug size={13} aria-hidden="true" />
            {t('nav.adapters', { ns: 'ui' })}
          </Link>
        }
      />

      <div className="p-6">
        <Panel
          title={t('scenarios.catalogue_title', { ns: 'ui', defaultValue: `Catalogue — ${scenarios.length} scénario${scenarios.length !== 1 ? 's' : ''}, ${validatedCount} validé${validatedCount !== 1 ? 's' : ''}` })}
        >
          <div
            className="rounded-md border border-[var(--color-border)] px-4 py-3 mb-4 text-sm text-[var(--color-text-secondary)]"
            data-testid="scenarios-v1-notice"
            style={{ background: 'var(--color-bg-elevated)' }}
          >
            {t('scenarios.v1_notice', {
              ns: 'ui',
              defaultValue:
                'En V1, la gestion avancée des scénarios (création, édition, filtres) est prévue dans une version ultérieure.',
            })}
          </div>

          {scenariosState.status === 'loading' && (
            <div className="h-32 animate-pulse rounded-md bg-[var(--color-bg-elevated)]" />
          )}

          {scenariosState.status === 'ok' && scenarios.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm border-collapse" aria-label={t('nav.scenarios', { ns: 'ui' })}>
                <thead>
                  <tr className="border-b border-[var(--color-border)]">
                    <th className="py-2 pr-4 text-left text-xs font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">ID</th>
                    <th className="py-2 pr-4 text-left text-xs font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">
                      {t('scenarios.classification', { ns: 'domains', defaultValue: 'Classification' })}
                    </th>
                    <th className="py-2 pr-4 text-left text-xs font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">
                      {t('scenarios.validation', { ns: 'domains', defaultValue: 'Validation' })}
                    </th>
                    <th className="py-2 text-left text-xs font-semibold uppercase tracking-wider text-[var(--color-text-secondary)]">
                      {t('scenarios.description', { ns: 'domains', defaultValue: 'Description' })}
                    </th>
                  </tr>
                </thead>
                <tbody data-testid="scenario-list">
                  {scenarios.map((s) => {
                    const cfg = classConfig[s.classification]
                    return (
                      <tr
                        key={s.id}
                        className="border-b border-[var(--color-border-subtle)] hover:bg-[var(--color-bg-elevated)]"
                        data-testid={`scenario-${s.id}`}
                      >
                        <td className="py-2 pr-4">
                          <span className="font-mono font-medium text-[var(--color-text-primary)]">{s.id}</span>
                        </td>
                        <td className="py-2 pr-4">
                          <span className={`rounded-full border px-2 py-0.5 text-xs ${cfg.cls}`}>
                            {t(cfg.label, { ns: 'domains' })}
                          </span>
                        </td>
                        <td className="py-2 pr-4">
                          {s.validated ? (
                            <span className="rounded-full border border-green-700/60 px-2 py-0.5 text-xs text-green-400">
                              {t('scenarios.validated', { ns: 'domains' })}
                            </span>
                          ) : (
                            <span className="rounded-full border border-yellow-700/60 px-2 py-0.5 text-xs text-yellow-400">
                              {t('scenarios.not_validated', { ns: 'domains' })}
                            </span>
                          )}
                        </td>
                        <td className="py-2 text-[var(--color-text-secondary)] text-xs">
                          {s.description ?? '—'}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>
    </main>
  )
}
