// src/frontend/src/routes/Learning.tsx — Centre d'apprentissage (T-07-G)
// UC couverts : UC-PED-001 à UC-PED-005
//
// Catalogue ateliers depuis GET /api/learning/workshops (A-07-2).
// Consultation : toujours accessible via WorkshopDialog (indépendante de l'état opérationnel).
// Démarrage : disponible si status=READY et required_capabilities satisfaites.
// Capacités WAF disponibles lues depuis GET /api/health (waf_capabilities).
// Restauration checkpoint : uniquement si requires_checkpoint=true, après confirmation.
// Vue formateur (UC-PED-005) : data_completeness N/A (stub).

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { simulatedWorkshops, simulatedHealth } from '@/fixtures/index'
import { apiFetch } from '@/lib/dataProvider'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'
import { WorkshopDialog } from '@/components/app/WorkshopDialog'
import { GlossaryView } from '@/components/app/GlossaryView'
import { cn } from '@/lib/utils'

const TAB_STORAGE_KEY = 'waf-learning-tab'
type LearningTab = 'experimentation' | 'administration' | 'terms'

function readTab(): LearningTab {
  try {
    const v = localStorage.getItem(TAB_STORAGE_KEY)
    if (v === 'experimentation' || v === 'administration' || v === 'terms') return v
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
  requires_checkpoint: boolean
  level: string
  duration_min: number
  prerequisites: string[]
  required_capabilities: string[]
  workspace: string
  // F62
  nature?: string | null
  destination_path?: string | null
  destination_tab?: string | null
  destination_label?: string | null
  metadata_warnings?: string[]
}

interface WorkshopsData {
  items: WorkshopItem[]
}

interface HealthData {
  waf_capabilities?: { available: string[]; adapter_type: string | null }
}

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

  const workshopsState = useData<WorkshopsData>(
    '/api/learning/workshops',
    simulatedWorkshops as unknown as WorkshopsData,
  )
  const healthState = useData<HealthData>(
    '/api/health',
    simulatedHealth as unknown as HealthData,
  )

  const workshops = workshopsState.status === 'ok' ? workshopsState.data.items : []
  const availableCaps = new Set(
    healthState.status === 'ok' ? (healthState.data.waf_capabilities?.available ?? []) : [],
  )
  const activeAdapterType =
    healthState.status === 'ok' ? (healthState.data.waf_capabilities?.adapter_type ?? null) : null

  const experimentation = workshops.filter((w) => w.workspace !== 'administration')
  const administration = workshops.filter((w) => w.workspace === 'administration')

  async function handleStart(workshop: WorkshopItem) {
    setStartError(null)
    setStartedId(null)
    setStartingId(workshop.id)
    try {
      await apiFetch<{ ok: boolean; checkpoint_restored?: boolean }>(
        `/api/learning/workshops/${workshop.id}/start`,
        { method: 'POST' },
      )
      setStartedId(workshop.id)
    } catch (err) {
      setStartError(err instanceof Error ? err.message : String(err))
    } finally {
      setStartingId(null)
    }
  }

  function renderWorkshopList(
    items: WorkshopItem[],
    listTestId = 'workshop-list',
    itemPrefix = 'workshop',
  ) {
    return (
      <ul className="grid gap-4 sm:grid-cols-2" data-testid={listTestId}>
        {items.map((workshop) => {
          const missingCaps = workshop.required_capabilities.filter((c) => !availableCaps.has(c))
          const isStartable = workshop.status === 'READY' && missingCaps.length === 0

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
              data-testid={`${itemPrefix}-${workshop.id}`}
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
                <WorkshopDialog
                  workshopId={workshop.id}
                  workshopTitle={workshop.title}
                  workshopStatus={workshop.status}
                  requiresCheckpoint={workshop.requires_checkpoint}
                  isStartable={isStartable}
                  missingCapabilities={missingCaps}
                  activeAdapterType={activeAdapterType}
                  hasRequiredCapabilities={workshop.required_capabilities.length > 0}
                  nature={workshop.nature}
                  destinationPath={workshop.destination_path}
                  destinationTab={workshop.destination_tab}
                  destinationLabel={workshop.destination_label}
                  metadataWarnings={workshop.metadata_warnings}
                  onStart={() => handleStart(workshop)}
                  starting={startingId === workshop.id}
                  startError={startedId !== workshop.id && startError ? startError : null}
                  startSuccess={startedId === workshop.id}
                >
                  <button
                    className="rounded-md border border-[var(--color-border)] px-4 py-2 text-sm font-medium text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
                    data-testid={`consult-btn-${workshop.id}`}
                  >
                    {t('learning.consult_workshop', { ns: 'ui', defaultValue: 'Consulter' })}
                  </button>
                </WorkshopDialog>
              </div>
            </li>
          )
        })}
      </ul>
    )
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

      {/* ── Onglets Expérimentation / Administration / Termes ──────────── */}
      <div className="px-6 pt-4 pb-0 border-b border-[var(--color-border)] flex gap-1">
        {(['experimentation', 'administration', 'terms'] as const).map((t_) => (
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
              : t_ === 'administration'
              ? t('learning.tab_administration', { ns: 'ui', defaultValue: 'Administration' })
              : t('learning.tab_terms', { ns: 'ui', defaultValue: 'Termes' })}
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

              {workshopsState.status === 'ok' && experimentation.length === 0 && (
                <Panel>
                  <p className="text-sm text-[var(--color-text-secondary)]" data-testid="workshops-empty">
                    {t('common.empty_state', { ns: 'ui' })}
                  </p>
                </Panel>
              )}

              {workshopsState.status === 'ok' && experimentation.length > 0 && renderWorkshopList(experimentation)}
            </div>

            {/* ── Colonne latérale : synthèse ────────────────────────────── */}
            <Panel title={t('learning.overview_title', { ns: 'ui', defaultValue: 'Catalogue' })}>
              <dl className="space-y-3 text-sm">
                {(['READY', 'PLANNED', 'DRAFT'] as const).map((s) => {
                  const count = experimentation.filter((w) => w.status === s).length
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
                    {experimentation.length}
                  </dd>
                </div>
              </dl>
            </Panel>
          </GridLayout>
        )}

        {/* ── Onglet Termes ───────────────────────────────────────────────── */}
        {tab === 'terms' && (
          <div data-testid="glossary-section">
            <GlossaryView />
          </div>
        )}

        {/* ── Onglet Administration ───────────────────────────────────────── */}
        {tab === 'administration' && (
          <div data-testid="admin-workshops-section">
            {workshopsState.status === 'loading' && (
              <div
                className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
                data-testid="admin-workshops-loading"
              />
            )}
            {workshopsState.status === 'error' && (
              <div
                role="alert"
                className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
              >
                {workshopsState.message}
              </div>
            )}
            {workshopsState.status === 'ok' && administration.length === 0 && (
              <Panel>
                <p className="text-sm text-[var(--color-text-secondary)]">
                  {t('common.empty_state', { ns: 'ui' })}
                </p>
              </Panel>
            )}
            {workshopsState.status === 'ok' && administration.length > 0 && renderWorkshopList(administration, 'admin-workshop-list', 'admin-workshop')}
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
