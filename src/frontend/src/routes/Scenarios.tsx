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

const classConfig: Record<ScenarioItem['classification'], { label: string; badge: string; strip: string }> = {
  malicious: { label: 'scenarios.classification_malicious', badge: 'border-red-700/60 text-red-400',    strip: 'bg-red-500' },
  benign:    { label: 'scenarios.classification_benign',    badge: 'border-green-700/60 text-green-400', strip: 'bg-green-500' },
  ambiguous: { label: 'scenarios.classification_ambiguous', badge: 'border-purple-700/60 text-purple-400', strip: 'bg-purple-500' },
  unknown:   { label: 'scenarios.classification_unknown',   badge: 'border-gray-700/60 text-gray-400',  strip: 'bg-gray-500' },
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
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {[...Array(3)].map((_, i) => (
                <div key={i} className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" />
              ))}
            </div>
          )}

          {scenariosState.status === 'ok' && scenarios.length > 0 && (
            <ul
              className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
              data-testid="scenario-list"
              aria-label={t('nav.scenarios', { ns: 'ui' })}
            >
              {scenarios.map((s) => {
                const cfg = classConfig[s.classification]
                return (
                  <li
                    key={s.id}
                    className="min-w-0 rounded-lg border border-[var(--color-border)] overflow-hidden flex flex-col"
                    style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
                    data-testid={`scenario-${s.id}`}
                  >
                    {/* Bande de couleur classification */}
                    <div className={`h-1 ${cfg.strip}`} />

                    {/* En-tête : ID + badge classification */}
                    <div className="px-4 pt-3 pb-2 flex items-start justify-between gap-2">
                      <span className="font-mono font-semibold text-sm text-[var(--color-text-primary)] leading-tight">
                        {s.id}
                      </span>
                      <span className={`rounded-full border px-2 py-0.5 text-xs shrink-0 ${cfg.badge}`}>
                        {t(cfg.label, { ns: 'domains' })}
                      </span>
                    </div>

                    {/* Corps : description */}
                    <div className="px-4 pb-3 flex-1">
                      <p className="text-xs text-[var(--color-text-secondary)] leading-relaxed">
                        {s.description ?? '—'}
                      </p>
                    </div>

                    {/* Pied : badge validation */}
                    <div className="px-4 pb-4 border-t border-[var(--color-border-subtle)] pt-2.5 flex items-center gap-2">
                      {s.validated ? (
                        <span className="rounded-full border border-green-700/60 px-2 py-0.5 text-xs text-green-400">
                          {t('scenarios.validated', { ns: 'domains' })}
                        </span>
                      ) : (
                        <span className="rounded-full border border-yellow-700/60 px-2 py-0.5 text-xs text-yellow-400">
                          {t('scenarios.not_validated', { ns: 'domains' })}
                        </span>
                      )}
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </Panel>
      </div>
    </main>
  )
}
