// src/frontend/src/routes/Scenarios.tsx — Scénarios (V1)
// En V1, les scénarios sont consultables depuis Adaptateurs (/adapters).
// Une vue dédiée avec filtres et édition est prévue hors périmètre V1.

import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { simulatedScenarios } from '@/fixtures/index'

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

  return (
    <main className="flex-1 p-6 space-y-6 max-w-2xl">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('nav.scenarios', { ns: 'ui' })}
      </h1>

      {/* Périmètre V1 */}
      <div
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-3 text-sm text-[var(--color-text-secondary)]"
        data-testid="scenarios-v1-notice"
      >
        {t('scenarios.v1_notice', {
          ns: 'ui',
          defaultValue:
            "En V1, le catalogue complet des scénarios est disponible depuis la section Adaptateurs. La gestion avancée (création, édition, filtres) est prévue dans une version ultérieure.",
        })}
        {' '}
        <Link
          to="/adapters"
          className="underline text-[var(--color-accent)]"
          data-testid="scenarios-adapters-link"
        >
          {t('nav.adapters', { ns: 'ui' })}
        </Link>
      </div>

      {/* Liste sommaire */}
      {scenariosState.status === 'loading' && (
        <div className="h-32 animate-pulse rounded-md bg-[var(--color-bg-elevated)]" />
      )}

      {scenariosState.status === 'ok' && scenarios.length > 0 && (
        <ul className="space-y-1" data-testid="scenario-list">
          {scenarios.map((s) => {
            const cls: Record<string, string> = {
              malicious: 'border-red-700/60 text-red-400',
              benign: 'border-green-700/60 text-green-400',
              ambiguous: 'border-purple-700/60 text-purple-400',
              unknown: 'border-gray-700/60 text-gray-400',
            }
            const classKey: Record<string, string> = {
              malicious: 'scenarios.classification_malicious',
              benign: 'scenarios.classification_benign',
              ambiguous: 'scenarios.classification_ambiguous',
              unknown: 'scenarios.classification_unknown',
            }
            return (
              <li
                key={s.id}
                className="flex flex-wrap items-center gap-2 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-2 text-xs"
                data-testid={`scenario-${s.id}`}
              >
                <span className="font-mono font-medium text-[var(--color-text-primary)]">
                  {s.id}
                </span>
                <span className={`rounded-full border px-2 py-0.5 text-xs ${cls[s.classification]}`}>
                  {t(classKey[s.classification], { ns: 'domains' })}
                </span>
                {s.validated && (
                  <span className="rounded-full border border-green-700/60 px-2 py-0.5 text-xs text-green-400">
                    {t('scenarios.validated', { ns: 'domains' })}
                  </span>
                )}
                {s.description && (
                  <span className="text-[var(--color-text-secondary)] ml-auto">
                    {s.description}
                  </span>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </main>
  )
}
