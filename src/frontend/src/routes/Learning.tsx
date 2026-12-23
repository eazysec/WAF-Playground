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
import { IS_SIMULATED, apiFetch } from '@/lib/dataProvider'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'

// ── Types ──────────────────────────────────────────────────────────────────────

type WorkshopStatus = 'READY' | 'PLANNED' | 'DRAFT'

interface WorkshopItem {
  id: string
  title: string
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
  const [instructorView, setInstructorView] = useState(false)
  const [startError, setStartError] = useState<string | null>(null)
  const [startingId, setStartingId] = useState<string | null>(null)
  const [startedId, setStartedId] = useState<string | null>(null)

  const workshopsState = useData<WorkshopsData>(
    '/api/learning/workshops',
    simulatedWorkshops as unknown as WorkshopsData,
  )

  const workshops = workshopsState.status === 'ok' ? workshopsState.data.items : []

  async function handleStart(workshop: WorkshopItem) {
    setStartError(null)
    setStartedId(null)
    if (IS_SIMULATED) {
      setStartError(t('simulated_api_call', { ns: 'errors', path: '/api/learning/start' }))
      return
    }
    setStartingId(workshop.id)
    try {
      await apiFetch(`/api/learning/workshops/${workshop.id}/start`, { method: 'POST' })
      setStartedId(workshop.id)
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
        subtitle={t('learning.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Ateliers pratiques de cybersécurité WAF. Lancez un atelier depuis cette page.',
        })}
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

      <div className="p-6 space-y-4 max-w-5xl">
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
            <p
              className="text-sm text-[var(--color-text-secondary)]"
              data-testid="workshops-empty"
            >
              {t('common.empty_state', { ns: 'ui' })}
            </p>
          </Panel>
        )}

        {workshopsState.status === 'ok' && workshops.length > 0 && (
          <ul className="space-y-3" data-testid="workshop-list">
            {workshops.map((workshop) => {
              const isStartable =
                workshop.status === 'READY' && workshop.min_lot <= CURRENT_LOT
              return (
                <li
                  key={workshop.id}
                  className="min-w-0 rounded-lg border border-[var(--color-border)] overflow-hidden"
                  style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
                  data-testid={`workshop-${workshop.id}`}
                >
                  <div className="p-4 space-y-3">
                    {/* En-tête : id/titre + badge statut */}
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                          {workshop.id}
                        </p>
                        {/* Titre affiché comme texte brut — jamais rendu comme HTML/Markdown */}
                        <p className="text-xs text-[var(--color-text-secondary)] mt-0.5">{workshop.title}</p>
                      </div>
                      <WorkshopStatusBadge status={workshop.status} />
                    </div>

                    {/* Méta : niveau · durée · lot min · prérequis */}
                    <dl className="grid grid-cols-2 sm:grid-cols-4 gap-x-4 gap-y-1.5 text-xs">
                      <div>
                        <dt className="text-[var(--color-text-secondary)]">
                          {t('learning.level', { ns: 'ui' })}
                        </dt>
                        <dd className="font-medium text-[var(--color-text-primary)]">{workshop.level}</dd>
                      </div>
                      <div>
                        <dt className="text-[var(--color-text-secondary)]">
                          {t('learning.duration', { ns: 'ui' })}
                        </dt>
                        <dd className="font-medium text-[var(--color-text-primary)]">{workshop.duration_min} min</dd>
                      </div>
                      <div>
                        <dt className="text-[var(--color-text-secondary)]">
                          {t('learning.min_lot', { ns: 'ui' })}
                        </dt>
                        <dd className="font-medium text-[var(--color-text-primary)]">{workshop.min_lot}</dd>
                      </div>
                      {workshop.prerequisites.length > 0 && (
                        <div>
                          <dt className="text-[var(--color-text-secondary)]">
                            {t('learning.prerequisites', { ns: 'ui' })}
                          </dt>
                          <dd className="font-medium text-[var(--color-text-primary)]">
                            {workshop.prerequisites.join(', ')}
                          </dd>
                        </div>
                      )}
                    </dl>

                    {/* Vue formateur : data_completeness (UC-PED-005) */}
                    {instructorView && (
                      <div
                        className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs"
                        data-testid={`instructor-view-${workshop.id}`}
                      >
                        <p className="font-medium text-[var(--color-text-primary)] mb-1">
                          {t('learning.instructor_view', { ns: 'ui' })}
                        </p>
                        <p
                          className="text-[var(--color-text-secondary)]"
                          data-testid={`data-completeness-${workshop.id}`}
                        >
                          {t('reports.completeness', { ns: 'ui', value: 'N/A' })}
                        </p>
                      </div>
                    )}

                    {/* Bouton Démarrer — absent si PLANNED/DRAFT ou lot insuffisant */}
                    {isStartable && (
                      <div className="space-y-1">
                        {/* En simulation : indiquer avant le clic que ça génère une erreur attendue */}
                        {IS_SIMULATED && (
                          <p
                            className="text-xs text-[var(--color-text-secondary)]"
                            data-testid={`simulated-note-${workshop.id}`}
                          >
                            {t('learning.simulated_start_note', { ns: 'ui' })}
                          </p>
                        )}
                        <button
                          className="rounded-md bg-[var(--color-action)] px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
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
                          <p
                            role="status"
                            className="text-xs text-[var(--color-sev-ok)]"
                            data-testid={`start-success-${workshop.id}`}
                          >
                            {t('learning.start_success', { ns: 'ui' })}
                          </p>
                        )}
                      </div>
                    )}

                    {/* Indication indisponibilité (sans bouton) */}
                    {!isStartable && (
                      <p
                        className="text-xs text-[var(--color-text-secondary)]"
                        data-testid={`unavailable-${workshop.id}`}
                      >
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
          <p
            role="alert"
            className="text-xs text-[var(--color-sev-critical)]"
            data-testid="start-error"
          >
            {startError}
          </p>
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
