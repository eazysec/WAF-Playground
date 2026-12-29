// src/frontend/src/routes/Learning.tsx — Centre d'apprentissage (T-07-G)
// UC couverts : UC-PED-001 à UC-PED-005
//
// Catalogue ateliers depuis GET /api/learning/workshops (A-07-2).
// DÉPENDANCE : la route GET /api/learning/workshops n'est pas encore implémentée
// côté backend dans le code livré. En mode réel, useData retourne une erreur explicite
// si le backend est absent (0 fallback silencieux — dataProvider.ts). En mode simulated,
// les fixtures simulatedWorkshops sont utilisées.
// La route POST /api/learning/workshops/{id}/start est également absente du backend livré.
// Ces routes seront implémentées côté backend dans le cadre du déploiement A-07-2.
// data_completeness en vue formateur : affiché avec la valeur constante N/A
// (stub — les données réelles viendraient de /api/runs/{id}/completeness).
// Atelier PLANNED/DRAFT ou lot minimum non qualifié → bouton Démarrer absent.
// Vue formateur (UC-PED-005) : data_completeness, liens rapports.
// Contenu Markdown non rendu dynamiquement. React JSX échappe par défaut.

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { simulatedWorkshops } from '@/fixtures/index'
import { apiFetch } from '@/lib/dataProvider'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'
import { cn } from '@/lib/utils'

const TAB_STORAGE_KEY = 'waf-learning-tab'
type LearningTab = 'experimentation' | 'administration'

function readTab(): LearningTab {
  try {
    const v = localStorage.getItem(TAB_STORAGE_KEY)
    if (v === 'experimentation' || v === 'administration') return v
  } catch { /* localStorage indisponible */ }
  return 'experimentation'
}

function writeTab(tab: LearningTab): void {
  try { localStorage.setItem(TAB_STORAGE_KEY, tab) } catch { /* silent */ }
}

// ── Types ──────────────────────────────────────────────────────────────────────

type WorkshopStatus = 'READY' | 'PLANNED' | 'DRAFT'

interface WorkshopItem {
  id: string
  title: string
  description?: string
  status: WorkshopStatus
  min_lot: number
  level: string
  duration_min: number
  prerequisites: string[]
  required_capabilities: string[]
}

interface WorkshopsData {
  items: WorkshopItem[]
}

// Lot actuellement qualifié — dans une vraie implémentation, viendrait de l'API.
const CURRENT_LOT = 7

// ── Composant principal ────────────────────────────────────────────────────────

export default function Learning() {
  const { t } = useTranslation(['ui', 'errors'])
  const [tab, setTab] = useState<LearningTab>(readTab)
  const [instructorView, setInstructorView] = useState(false)

  function switchTab(next: LearningTab) {
    writeTab(next)
    setTab(next)
  }
  const [startError, setStartError] = useState<string | null>(null)
  const [startingId, setStartingId] = useState<string | null>(null)
  const [startedId, setStartedId] = useState<string | null>(null)
  const [startedInstructions, setStartedInstructions] = useState<string | null>(null)

  const workshopsState = useData<WorkshopsData>(
    '/api/learning/workshops',
    simulatedWorkshops as unknown as WorkshopsData,
  )

  const workshops = workshopsState.status === 'ok' ? workshopsState.data.items : []

  async function handleStart(workshop: WorkshopItem) {
    setStartError(null)
    setStartedId(null)
    setStartedInstructions(null)
    setStartingId(workshop.id)
    try {
      const result = await apiFetch<{ ok: boolean; instructions_md?: string }>(
        `/api/learning/workshops/${workshop.id}/start`,
        { method: 'POST' },
      )
      setStartedId(workshop.id)
      setStartedInstructions(result.instructions_md ?? null)
    } catch (err) {
      setStartError(err instanceof Error ? err.message : String(err))
    } finally {
      setStartingId(null)
    }
  }

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title={t('learning.title', { ns: 'ui' })}
        subtitle={t('learning.page_subtitle', { ns: 'ui' })}
        action={
          <button
            className={[
              'rounded-md border px-3 py-1.5 text-xs font-medium transition-colors',
              instructorView
                ? 'border-[var(--color-accent)]/60 text-[var(--color-accent)] bg-[var(--color-bg-elevated)]'
                : 'border-[var(--color-border)] text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]',
            ].join(' ')}
            onClick={() => setInstructorView((v) => !v)}
            data-testid="instructor-view-btn"
          >
            {t('learning.instructor_view', { ns: 'ui' })}
          </button>
        }
      />

      {/* ── Onglets Expérimentation / Administration ───────────────────── */}
      <div className="px-6 pt-4 pb-0 border-b border-[var(--color-border)] flex gap-1">
        {(['experimentation', 'administration'] as const).map((t_) => (
          <button
            key={t_}
            onClick={() => switchTab(t_)}
            data-testid={`tab-${t_}`}
            aria-selected={tab === t_}
            className={cn(
              'px-4 py-2 text-sm font-medium rounded-t border-b-2 transition-colors',
              tab === t_
                ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                : 'border-transparent text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
            )}
          >
            {t_ === 'experimentation'
              ? t('learning.tab_experimentation', { ns: 'ui', defaultValue: 'Expérimentation' })
              : t('learning.tab_administration', { ns: 'ui', defaultValue: 'Administration' })}
          </button>
        ))}
      </div>

      {/* ── Contenu par onglet ────────────────────────────────────────────── */}
      <div className="p-6">
        {tab === 'experimentation' && (
          <GridLayout cols="asymLeft">
            {/* ── Colonne principale : liste des ateliers ──────────────────── */}
            <div className="space-y-4 min-w-0">
              {workshopsState.status === 'loading' && (
                <div
                  className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
                  data-testid="workshops-loading"
                />
              )}

              {workshopsState.status === 'error' && (
                <div
                  role="alert"
                  className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
                  data-testid="workshops-error"
                >
                  {workshopsState.message}
                </div>
              )}

              {workshopsState.status === 'ok' && workshops.length === 0 && (
                <Panel>
                  <p className="text-sm text-[var(--color-text-secondary)]" data-testid="workshops-empty">
                    {t('common.empty_state', { ns: 'ui' })}
                  </p>
                </Panel>
              )}

              {workshopsState.status === 'ok' && workshops.length > 0 && (
                <ul className="grid gap-4 sm:grid-cols-2" data-testid="workshop-list">
                  {workshops.map((workshop) => {
                    const isStartable =
                      workshop.status === 'READY' && workshop.min_lot <= CURRENT_LOT
                    const stripCls: Record<WorkshopStatus, string> = {
                      READY: 'bg-green-500',
                      PLANNED: 'bg-gray-500',
                      DRAFT: 'bg-yellow-500',
                    }
                    return (
                      <li
                        key={workshop.id}
                        className="min-w-0 rounded-lg border border-[var(--color-border)] overflow-hidden flex flex-col"
                        style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
                        data-testid={`workshop-${workshop.id}`}
                      >
                        <div className={`h-1 ${stripCls[workshop.status]}`} />
                        <div className="px-4 pt-3 pb-0 flex items-center justify-between gap-2">
                          <WorkshopStatusBadge status={workshop.status} />
                          <span className="text-xs text-[var(--color-text-secondary)]">
                            {workshop.level} · {workshop.duration_min} min
                          </span>
                        </div>
                        <div className="px-4 pt-3 pb-3 flex-1 space-y-1 min-w-0">
                          <p className="text-sm font-semibold text-[var(--color-text-primary)] leading-snug">
                            {workshop.title}
                          </p>
                          {workshop.description && (
                            <p className="text-xs text-[var(--color-text-secondary)] leading-relaxed">
                              {workshop.description}
                            </p>
                          )}
                        </div>
                        <div className="px-4 pb-4 pt-2 border-t border-[var(--color-border-subtle)] space-y-2">
                          {workshop.prerequisites.length > 0 && (
                            <dl className="text-xs">
                              <div className="flex gap-2">
                                <dt className="text-[var(--color-text-secondary)]">
                                  {t('learning.prerequisites', { ns: 'ui' })}
                                </dt>
                                <dd className="font-medium text-[var(--color-text-primary)]">
                                  {workshop.prerequisites.join(', ')}
                                </dd>
                              </div>
                            </dl>
                          )}
                          {instructorView && (
                            <div
                              className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs"
                              data-testid={`instructor-view-${workshop.id}`}
                            >
                              <p className="font-medium text-[var(--color-text-primary)] mb-1">
                                {t('learning.instructor_view', { ns: 'ui' })}
                              </p>
                              <p className="text-[var(--color-text-secondary)]" data-testid={`data-completeness-${workshop.id}`}>
                                {t('reports.completeness', { ns: 'ui', value: 'N/A' })}
                              </p>
                            </div>
                          )}
                          {isStartable && (
                            <div className="space-y-1">
                              <button
                                className="rounded-md bg-[var(--color-action)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                                onClick={() => handleStart(workshop)}
                                disabled={startingId === workshop.id}
                                aria-busy={startingId === workshop.id}
                                data-testid={`start-btn-${workshop.id}`}
                              >
                                {startingId === workshop.id
                                  ? t('learning.starting_workshop', { ns: 'ui' })
                                  : t('learning.start_workshop', { ns: 'ui' })}
                              </button>
                              {startedId === workshop.id && (
                                <p role="status" className="text-xs text-[var(--color-sev-ok)]" data-testid={`start-success-${workshop.id}`}>
                                  {startedInstructions
                                    ? t('learning.start_success_instructions', { ns: 'ui' })
                                    : t('learning.start_success', { ns: 'ui' })}
                                </p>
                              )}
                            </div>
                          )}
                          {!isStartable && (
                            <p className="text-xs text-[var(--color-text-secondary)]" data-testid={`unavailable-${workshop.id}`}>
                              {workshop.status === 'DRAFT'
                                ? t('learning.draft_unavailable', { ns: 'ui' })
                                : workshop.min_lot > CURRENT_LOT
                                ? t('learning.lot_unavailable', { ns: 'ui' })
                                : t('learning.planned_unavailable', { ns: 'ui' })}
                            </p>
                          )}
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}

              {startError && (
                <p role="alert" className="text-xs text-[var(--color-sev-critical)]" data-testid="start-error">
                  {startError}
                </p>
              )}
            </div>

            {/* ── Colonne latérale : synthèse ────────────────────────────── */}
            <Panel title={t('learning.overview_title', { ns: 'ui', defaultValue: 'Catalogue' })}>
              <dl className="space-y-3 text-sm">
                {(['READY', 'PLANNED', 'DRAFT'] as const).map((s) => {
                  const count = workshops.filter((w) => w.status === s).length
                  const labelKey: Record<typeof s, string> = {
                    READY: 'learning.status_ready',
                    PLANNED: 'learning.status_planned',
                    DRAFT: 'learning.status_draft',
                  }
                  const colorCls: Record<typeof s, string> = {
                    READY: 'text-green-400',
                    PLANNED: 'text-gray-400',
                    DRAFT: 'text-yellow-400',
                  }
                  return (
                    <div key={s} className="flex items-center justify-between">
                      <dt className="text-[var(--color-text-secondary)]">
                        {t(labelKey[s], { ns: 'ui', defaultValue: s })}
                      </dt>
                      <dd className={`font-semibold tabular-nums ${colorCls[s]}`}>{count}</dd>
                    </div>
                  )
                })}
                <div className="border-t border-[var(--color-border)] pt-3 flex items-center justify-between">
                  <dt className="text-[var(--color-text-secondary)]">Total</dt>
                  <dd className="font-semibold tabular-nums text-[var(--color-text-primary)]">
                    {workshops.length}
                  </dd>
                </div>
              </dl>
            </Panel>
          </GridLayout>
        )}

        {/* ── Instructions de l'atelier démarré ──────────────────────────── */}
        {tab === 'experimentation' && startedInstructions && (
          <div className="mt-6" data-testid="workshop-instructions">
            <Panel title={t('learning.instructions_title', { ns: 'ui' })}>
              <div className="flex justify-end mb-3">
                <button
                  className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
                  onClick={() => { setStartedId(null); setStartedInstructions(null) }}
                  data-testid="close-instructions-btn"
                >
                  {t('common.close', { ns: 'ui' })}
                </button>
              </div>
              <pre
                className="text-sm text-[var(--color-text-primary)] whitespace-pre-wrap leading-relaxed"
                data-testid="instructions-content"
              >
                {startedInstructions}
              </pre>
            </Panel>
          </div>
        )}

        {/* ── Onglet Administration ───────────────────────────────────────── */}
        {tab === 'administration' && (
          <div data-testid="admin-workshops-section">
            <ul className="grid gap-4 sm:grid-cols-2">
              <li
                className="min-w-0 rounded-lg border border-[var(--color-border)] overflow-hidden flex flex-col"
                style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
                data-testid="admin-workshop-W-12"
              >
                <div className="h-1 bg-yellow-500" />
                <div className="px-4 pt-3 pb-0 flex items-center justify-between gap-2">
                  <span className="rounded-full border border-yellow-700/60 text-yellow-400 px-2 py-0.5 text-xs">
                    {t('learning.status_draft', { ns: 'ui' })}
                  </span>
                  <span className="text-xs text-[var(--color-text-secondary)]">
                    {t('learning.level', { ns: 'ui' })} 3/5 · 120 min
                  </span>
                </div>
                <div className="px-4 pt-3 pb-3 flex-1 space-y-1 min-w-0">
                  <p className="text-sm font-semibold text-[var(--color-text-primary)] leading-snug">
                    W-12 · {t('learning.w12_title', { ns: 'ui' })}
                  </p>
                  <p className="text-xs text-[var(--color-text-secondary)] leading-relaxed">
                    {t('learning.w12_description', { ns: 'ui' })}
                  </p>
                </div>
                <div className="px-4 pb-4 pt-2 border-t border-[var(--color-border-subtle)] space-y-2">
                  {instructorView && (
                    <div
                      className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs"
                      data-testid="instructor-view-W-12"
                    >
                      <p className="font-medium text-[var(--color-text-primary)] mb-1">
                        {t('learning.instructor_view', { ns: 'ui' })}
                      </p>
                      <p className="text-[var(--color-text-secondary)]" data-testid="data-completeness-W-12">
                        {t('reports.completeness', { ns: 'ui', value: 'N/A' })}
                      </p>
                    </div>
                  )}
                  <p className="text-xs text-[var(--color-text-secondary)]" data-testid="unavailable-W-12">
                    {t('learning.draft_unavailable', { ns: 'ui' })}
                  </p>
                </div>
              </li>
            </ul>
          </div>
        )}
      </div>
    </main>
  )
}

// ── WorkshopStatusBadge ───────────────────────────────────────────────────────

function WorkshopStatusBadge({ status }: { status: WorkshopStatus }) {
  const { t } = useTranslation('ui')
  const cls: Record<WorkshopStatus, string> = {
    READY: 'border-green-700/60 text-green-400',
    PLANNED: 'border-gray-700/60 text-gray-400',
    DRAFT: 'border-yellow-700/60 text-yellow-400',
  }
  const labelKey: Record<WorkshopStatus, string> = {
    READY: 'learning.status_ready',
    PLANNED: 'learning.status_planned',
    DRAFT: 'learning.status_draft',
  }
  return (
    <span
      className={`rounded-full border px-2 py-0.5 text-xs ${cls[status]}`}
      data-testid={`status-badge-${status}`}
      aria-label={t(labelKey[status], { defaultValue: status })}
    >
      {t(labelKey[status], { defaultValue: status })}
    </span>
  )
}
