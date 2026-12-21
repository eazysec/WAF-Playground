// src/frontend/src/routes/Checkpoints.tsx — Points de contrôle (T-07-G)
// UC couverts : UC-CKPT-001 à UC-CKPT-005
//
// Contrat backend (LOT-05) :
//   GET  /api/checkpoints        → CheckpointItem[]  (tableau JSON — pas d'enveloppe items)
//   POST /api/checkpoints        → 201 CheckpointItem — corps CheckpointCreate requis
//   POST /api/checkpoints/{id}/restore → restauration avec confirmation saisie (D-38)
//   GET  /api/resets/status      → { status, activeRuns } — garde de création
//
// Champs camelCase : alias_generator=to_camel dans le schéma Pydantic (LOT-05).
// factory / instructor : protected=true → boutons Supprimer et Modifier absents (D-38).
// --force absent de l'UI.

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { simulatedCheckpoints, simulatedResetStatus } from '@/fixtures/index'
import { IS_SIMULATED, apiFetch } from '@/lib/dataProvider'

// ── Types ──────────────────────────────────────────────────────────────────────

type CheckpointRole = 'factory' | 'instructor' | 'user'

// Correspond à CheckpointResponse (alias camelCase via alias_generator=to_camel)
interface CheckpointItem {
  id: string
  name: string
  description?: string
  role: CheckpointRole
  protected: boolean
  createdAt: string
  targetMode: string
  targetConfigSnapshot: string
  targetImageDigest: string
  scenarioCorpusHash: string
  wafImageDigest?: string
  configurationSnapshotId?: string
}

// Correspond à EnvStatusResponse (camelCase)
interface EnvStatusData {
  status: string
  activeRuns: number
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function Checkpoints() {
  const { t } = useTranslation(['ui', 'errors'])
  const [restoreTarget, setRestoreTarget] = useState<CheckpointItem | null>(null)
  const [restoreConfirmName, setRestoreConfirmName] = useState('')
  const [restoreError, setRestoreError] = useState<string | null>(null)
  const [createError, setCreateError] = useState<string | null>(null)
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [createName, setCreateName] = useState('')

  // GET /api/checkpoints → CheckpointItem[] (tableau direct, pas d'enveloppe)
  const checkpointsState = useData<CheckpointItem[]>(
    '/api/checkpoints',
    simulatedCheckpoints as unknown as CheckpointItem[],
  )

  // Garde de création : GET /api/resets/status → activeRuns > 0 bloque la création.
  // Bouton désactivé tant que l'état n'est pas confirmé (loading ou error = prudent).
  // { skip: IS_SIMULATED } : en mode démo la garde n'est pas nécessaire.
  const statusState = useData<EnvStatusData>(
    '/api/resets/status',
    simulatedResetStatus as unknown as EnvStatusData,
    { skip: IS_SIMULATED },
  )

  const checkpoints = checkpointsState.status === 'ok' ? checkpointsState.data : []

  // Bouton activé uniquement après confirmation explicite de l'absence de run actif.
  const createAllowed =
    statusState.status === 'ok' && statusState.data.activeRuns === 0
  const hasActiveRun =
    statusState.status === 'ok' && statusState.data.activeRuns > 0

  async function handleCreate() {
    if (!createAllowed || hasActiveRun) return
    if (IS_SIMULATED) {
      setCreateError(t('simulated_api_call', { ns: 'errors', path: '/api/checkpoints' }))
      return
    }
    if (!createName.trim()) return
    try {
      // Corps requis par CheckpointCreate (LOT-05).
      // targetMode, targetImageDigest, scenarioCorpusHash : valeurs à récupérer
      // depuis un endpoint d'état du lab (A-07-2 — à implémenter côté backend).
      await apiFetch('/api/checkpoints', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: createName.trim(),
          role: 'user',
          targetMode: '',
          targetConfigSnapshot: '{}',
          targetImageDigest: '',
          scenarioCorpusHash: '',
        }),
      })
      setShowCreateForm(false)
      setCreateName('')
      setCreateError(null)
      window.location.reload()
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : String(err))
    }
  }

  async function handleRestore() {
    if (!restoreTarget) return
    if (restoreConfirmName !== restoreTarget.name) {
      setRestoreError(t('checkpoints.confirm_restore', { ns: 'ui' }))
      return
    }
    if (IS_SIMULATED) {
      setRestoreError(t('simulated_api_call', { ns: 'errors', path: '/api/checkpoints/restore' }))
      return
    }
    try {
      await apiFetch(`/api/checkpoints/${restoreTarget.id}/restore`, { method: 'POST' })
      setRestoreTarget(null)
      setRestoreConfirmName('')
      setRestoreError(null)
    } catch (err) {
      setRestoreError(err instanceof Error ? err.message : String(err))
    }
  }

  return (
    <main className="flex-1 p-6 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
          {t('checkpoints.title', { ns: 'ui' })}
        </h1>

        {/* Création checkpoint user — désactivée si run actif ou état non confirmé */}
        <div>
          <button
            className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)] disabled:opacity-50"
            onClick={() => { setShowCreateForm(true); setCreateError(null) }}
            disabled={!createAllowed}
            data-testid="create-checkpoint-btn"
          >
            {t('checkpoints.create', { ns: 'ui' })}
          </button>
          {hasActiveRun && (
            <p
              role="alert"
              className="mt-1 text-xs text-[var(--color-sev-critical)]"
              data-testid="run-active-error"
            >
              {t('checkpoints.run_active_blocked', { ns: 'ui' })}
            </p>
          )}
          {createError && (
            <p
              role="alert"
              className="mt-1 text-xs text-[var(--color-sev-critical)]"
              data-testid="create-error"
            >
              {createError}
            </p>
          )}
        </div>
      </div>

      {/* Mini-formulaire de création (nom + confirmation) */}
      {showCreateForm && (
        <section
          className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4 space-y-3"
          data-testid="create-form"
        >
          <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
            {t('checkpoints.create', { ns: 'ui' })}
          </h2>
          <input
            type="text"
            className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
            value={createName}
            onChange={(e) => setCreateName(e.target.value)}
            placeholder={t('checkpoints.create_name', { ns: 'ui' })}
            data-testid="create-name-input"
          />
          <div className="flex gap-2">
            <button
              className="rounded-md bg-[var(--color-action)] px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
              onClick={handleCreate}
              disabled={!createName.trim()}
              data-testid="create-confirm-btn"
            >
              {t('common.confirm', { ns: 'ui' })}
            </button>
            <button
              className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)]"
              onClick={() => { setShowCreateForm(false); setCreateName(''); setCreateError(null) }}
              data-testid="create-cancel-btn"
            >
              {t('common.cancel', { ns: 'ui' })}
            </button>
          </div>
        </section>
      )}

      {checkpointsState.status === 'loading' && (
        <div
          className="h-32 animate-pulse rounded-md bg-[var(--color-bg-elevated)]"
          data-testid="checkpoints-loading"
        />
      )}

      {checkpointsState.status === 'error' && (
        <div
          role="alert"
          className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
          data-testid="checkpoints-error"
        >
          {checkpointsState.message}
        </div>
      )}

      {checkpointsState.status === 'ok' && checkpoints.length === 0 && (
        <p
          className="text-sm text-[var(--color-text-secondary)]"
          data-testid="checkpoints-empty"
        >
          {t('common.empty_state', { ns: 'ui' })}
        </p>
      )}

      {checkpointsState.status === 'ok' && checkpoints.length > 0 && (
        <ul className="space-y-3" data-testid="checkpoint-list">
          {checkpoints.map((ckpt) => (
            <li
              key={ckpt.id}
              className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4 space-y-2"
              data-testid={`checkpoint-${ckpt.id}`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                    {ckpt.name}
                  </p>
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('checkpoints.role', { ns: 'ui' })}: {ckpt.role}
                  </p>
                </div>
                <RoleBadge role={ckpt.role} />
              </div>

              <dl className="grid grid-cols-1 gap-y-1 text-xs">
                <div>
                  <dt className="text-[var(--color-text-secondary)]">
                    {t('checkpoints.created_at', { ns: 'ui' })}
                  </dt>
                  <dd className="font-mono text-[var(--color-text-primary)]">
                    {new Date(ckpt.createdAt).toLocaleString()}
                  </dd>
                </div>
                <div>
                  <dt className="text-[var(--color-text-secondary)]">
                    {t('checkpoints.hash_corpus', { ns: 'ui' })}
                  </dt>
                  <dd className="font-mono text-[var(--color-text-primary)] truncate">
                    {ckpt.scenarioCorpusHash}
                  </dd>
                </div>
                <div>
                  <dt className="text-[var(--color-text-secondary)]">
                    {t('checkpoints.digest_image', { ns: 'ui' })}
                  </dt>
                  <dd className="font-mono text-[var(--color-text-primary)] truncate">
                    {ckpt.targetImageDigest}
                  </dd>
                </div>
              </dl>

              {/* Protection factory/instructor : protected=true → notices affichées, boutons absents */}
              {ckpt.protected && (
                <p
                  className="text-xs text-[var(--color-text-secondary)]"
                  data-testid={`protected-notice-${ckpt.id}`}
                >
                  {ckpt.role === 'factory'
                    ? t('checkpoints.factory_protected', { ns: 'ui' })
                    : t('checkpoints.instructor_protected', { ns: 'ui' })}
                </p>
              )}

              {/* Bouton Restaurer — toujours présent */}
              <button
                className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
                onClick={() => {
                  setRestoreTarget(ckpt)
                  setRestoreConfirmName('')
                  setRestoreError(null)
                }}
                data-testid={`restore-btn-${ckpt.id}`}
              >
                {t('common.restore', { ns: 'ui' })}
              </button>
            </li>
          ))}
        </ul>
      )}

      {/* Boîte de dialogue restauration avec confirmation (D-38) */}
      {restoreTarget && (
        <section
          aria-label={t('checkpoints.restore', { ns: 'ui' })}
          className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4 space-y-3"
          data-testid="restore-dialog"
        >
          <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
            {t('checkpoints.restore', { ns: 'ui' })} : {restoreTarget.name}
          </h2>
          <p className="text-xs text-[var(--color-text-secondary)]">
            {t('checkpoints.confirm_restore', { ns: 'ui' })}
          </p>
          <input
            type="text"
            className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
            value={restoreConfirmName}
            onChange={(e) => setRestoreConfirmName(e.target.value)}
            placeholder={restoreTarget.name}
            data-testid="restore-confirm-input"
          />
          {restoreError && (
            <p
              role="alert"
              className="text-xs text-[var(--color-sev-critical)]"
              data-testid="restore-error"
            >
              {restoreError}
            </p>
          )}
          <div className="flex gap-2">
            <button
              className="rounded-md bg-[var(--color-action)] px-3 py-1.5 text-xs font-medium text-white"
              onClick={handleRestore}
              data-testid="restore-confirm-btn"
            >
              {t('checkpoints.restore', { ns: 'ui' })}
            </button>
            <button
              className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)]"
              onClick={() => { setRestoreTarget(null); setRestoreError(null) }}
              data-testid="restore-cancel-btn"
            >
              {t('common.cancel', { ns: 'ui' })}
            </button>
          </div>
        </section>
      )}
    </main>
  )
}

// ── RoleBadge ─────────────────────────────────────────────────────────────────

function RoleBadge({ role }: { role: CheckpointRole }) {
  const cls: Record<CheckpointRole, string> = {
    factory: 'border-purple-700/60 text-purple-400',
    instructor: 'border-blue-700/60 text-blue-400',
    user: 'border-green-700/60 text-green-400',
  }
  return (
    <span
      className={`rounded-full border px-2 py-0.5 text-xs ${cls[role]}`}
      data-testid={`role-badge-${role}`}
    >
      {role}
    </span>
  )
}
