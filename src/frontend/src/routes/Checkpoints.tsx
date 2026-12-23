// src/frontend/src/routes/Checkpoints.tsx — Points de contrôle (T-07-G)
// UC couverts : UC-CKPT-001 à UC-CKPT-005
//
// Contrat backend (LOT-05) :
//   GET  /api/checkpoints        → CheckpointItem[]  (tableau JSON — pas d'enveloppe items)
//   POST /api/checkpoints        → 201 CheckpointItem — corps CheckpointCreate requis
//   POST /api/checkpoints/{id}/restore → restauration avec confirmation saisie (D-38)
//   GET  /api/resets/status      → { status, activeRuns } — garde active-run
//
// Champs camelCase : alias_generator=to_camel dans le schéma Pydantic (LOT-05).
// factory / instructor : protected=true → boutons Supprimer et Modifier absents (D-38).
// --force absent de l'UI.
//
// CRÉATION CHECKPOINT USER — CLI uniquement (D-38 / A-07-2) :
// Le bouton est présent mais définitivement désactivé. POST /api/checkpoints exige
// target_mode (IN 'observe'|'simulate'|'secure'), target_image_digest et
// scenario_corpus_hash — valeurs issues des variables d'environnement backend
// (TARGET_IMAGE_DIGEST, SCENARIO_CORPUS_HASH). Aucun endpoint du backend livré
// n'expose ces métadonnées au frontend. La création depuis l'UI enverrait des
// valeurs invalides qui violeraient la contrainte SQL et empêcheraient toute
// restauration ultérieure. Instruction opérationnelle : waf checkpoint save.

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Terminal } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { simulatedCheckpoints, simulatedResetStatus } from '@/fixtures/index'
import { IS_SIMULATED, apiFetch } from '@/lib/dataProvider'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'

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

  // La garde active-run reste utile pour informer l'utilisateur (belt-and-suspenders).
  // Le bouton est définitivement désactivé (voir commentaire en tête de fichier).
  const hasActiveRun =
    statusState.status === 'ok' && statusState.data.activeRuns > 0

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
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title={t('checkpoints.title', { ns: 'ui' })}
        subtitle={t('checkpoints.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Snapshots de l\'état du lab. Restauration avec confirmation. Création via CLI uniquement.',
        })}
      />

      <div className="p-6 space-y-5 max-w-5xl">
        {/* Notice création CLI — déplacée depuis le PageHeader pour éviter l'overflow mobile */}
        <div className="flex flex-wrap items-center gap-3">
          <button
            className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] disabled:opacity-40 cursor-not-allowed"
            disabled
            data-testid="create-checkpoint-btn"
          >
            {t('checkpoints.create', { ns: 'ui' })}
          </button>
          <p
            className="flex items-center gap-1 text-xs text-[var(--color-text-secondary)]"
            data-testid="create-cli-required"
          >
            <Terminal size={11} aria-hidden="true" />
            {t('checkpoints.create_cli_only', { ns: 'ui' })}
          </p>
          {hasActiveRun && (
            <p
              role="alert"
              className="text-xs text-[var(--color-sev-critical)]"
              data-testid="run-active-error"
            >
              {t('checkpoints.run_active_blocked', { ns: 'ui' })}
            </p>
          )}
        </div>
        {checkpointsState.status === 'loading' && (
          <div
            className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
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
          <Panel>
            <p
              className="text-sm text-[var(--color-text-secondary)]"
              data-testid="checkpoints-empty"
            >
              {t('common.empty_state', { ns: 'ui' })}
            </p>
          </Panel>
        )}

        {checkpointsState.status === 'ok' && checkpoints.length > 0 && (
          <ul className="space-y-3" data-testid="checkpoint-list">
            {checkpoints.map((ckpt) => (
              <li
                key={ckpt.id}
                className="rounded-lg border border-[var(--color-border)] p-4 space-y-3"
                style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
                data-testid={`checkpoint-${ckpt.id}`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                      {ckpt.name}
                    </p>
                    {ckpt.description && (
                      <p className="mt-0.5 text-xs text-[var(--color-text-secondary)]">{ckpt.description}</p>
                    )}
                  </div>
                  <RoleBadge role={ckpt.role} />
                </div>

                <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-2 text-xs">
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
                  <div className="sm:col-span-2">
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
                  className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)] hover:text-[var(--color-text-primary)]"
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
          <Panel title={`${t('checkpoints.restore', { ns: 'ui' })} : ${restoreTarget.name}`}>
            <div className="space-y-3" data-testid="restore-dialog">
              <p className="text-xs text-[var(--color-text-secondary)]">
                {t('checkpoints.confirm_restore', { ns: 'ui' })}
              </p>
              <input
                type="text"
                className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-accent)] focus:outline-none"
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
                  className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
                  onClick={() => { setRestoreTarget(null); setRestoreError(null) }}
                  data-testid="restore-cancel-btn"
                >
                  {t('common.cancel', { ns: 'ui' })}
                </button>
              </div>
            </div>
          </Panel>
        )}
      </div>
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
