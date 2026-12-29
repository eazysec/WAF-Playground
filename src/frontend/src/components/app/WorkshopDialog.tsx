// src/frontend/src/components/app/WorkshopDialog.tsx
// Dialog de consultation et démarrage d'un atelier.
// Consultation : toujours accessible, indépendante de l'état opérationnel.
// Démarrage : visible si READY + capacités disponibles. Confirmation avant POST si requires_checkpoint.

import { useState, useEffect } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { apiFetch, IS_SIMULATED } from '@/lib/dataProvider'
import { SimpleMarkdown } from '@/components/app/SimpleMarkdown'

interface WorkshopDetail {
  content_md?: string
}

interface Props {
  workshopId: string
  workshopTitle: string
  workshopStatus: string
  requiresCheckpoint: boolean
  isStartable: boolean
  missingCapabilities: string[]
  activeAdapterType?: string | null
  onStart: () => void
  starting: boolean
  startError: string | null
  startSuccess: boolean
  fixtureContent?: string
  children: React.ReactNode
}

export function WorkshopDialog({
  workshopId,
  workshopTitle,
  workshopStatus,
  requiresCheckpoint,
  isStartable,
  missingCapabilities,
  activeAdapterType,
  onStart,
  starting,
  startError,
  startSuccess,
  fixtureContent,
  children,
}: Props) {
  const [open, setOpen] = useState(false)
  const [content, setContent] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [confirmVisible, setConfirmVisible] = useState(false)

  useEffect(() => {
    if (!open) return
    setContent(null)
    setLoadError(null)
    setConfirmVisible(false)

    if (IS_SIMULATED) {
      setContent(fixtureContent ?? `# ${workshopTitle}\n\n*Contenu de démonstration — mode simulé.*`)
      return
    }

    apiFetch<WorkshopDetail>(`/api/learning/workshops/${workshopId}`)
      .then((data) => setContent(data.content_md ?? ''))
      .catch((err) => setLoadError(err instanceof Error ? err.message : String(err)))
  }, [open, workshopId, workshopTitle, fixtureContent])

  function handleStartClick() {
    if (requiresCheckpoint) {
      setConfirmVisible(true)
    } else {
      onStart()
    }
  }

  function handleConfirm() {
    setConfirmVisible(false)
    onStart()
  }

  const showStartButton = workshopStatus === 'READY'

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>{children}</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/50 z-40" />
        <Dialog.Content
          className="fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-50
            w-full max-w-2xl max-h-[85vh] flex flex-col
            rounded-lg border border-[var(--color-border)] bg-[var(--color-bg-surface)] shadow-xl"
          aria-describedby={`workshop-desc-${workshopId}`}
        >
          {/* En-tête */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--color-border)]">
            <Dialog.Title className="text-base font-semibold text-[var(--color-text-primary)]">
              {workshopTitle}
            </Dialog.Title>
            <Dialog.Close
              className="rounded p-1 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
              aria-label="Fermer"
            >
              ✕
            </Dialog.Close>
          </div>

          {/* Contenu markdown */}
          <div id={`workshop-desc-${workshopId}`} className="flex-1 overflow-y-auto px-6 py-4 min-h-0">
            {loadError && (
              <p className="text-sm text-[var(--color-sev-critical)]" role="alert">{loadError}</p>
            )}
            {!loadError && content === null && (
              <div className="h-24 animate-pulse rounded bg-[var(--color-bg-elevated)]" aria-label="Chargement…" />
            )}
            {content !== null && (
              <SimpleMarkdown content={content} />
            )}
          </div>

          {/* Zone de démarrage */}
          <div className="px-6 py-4 border-t border-[var(--color-border)] space-y-2">
            {/* Capacités manquantes */}
            {showStartButton && !isStartable && missingCapabilities.length > 0 && (
              <p className="text-xs text-[var(--color-sev-warning)]" data-testid={`caps-missing-${workshopId}`}>
                {'Capacité(s) WAF requise(s) : '}
                {missingCapabilities.map((c) => (
                  <code key={c} className="mx-0.5 bg-[var(--color-bg-elevated)] px-1 rounded">{c}</code>
                ))}
                {activeAdapterType && ` (adaptateur actif : ${activeAdapterType})`}.
              </p>
            )}

            {/* Erreur démarrage */}
            {startError && (
              <p className="text-xs text-[var(--color-sev-critical)]" role="alert">{startError}</p>
            )}

            {/* Succès */}
            {startSuccess && !startError && (
              <p className="text-xs text-[var(--color-sev-ok)]" role="status">Atelier démarré.</p>
            )}

            {/* Bouton démarrage */}
            {showStartButton && isStartable && !confirmVisible && (
              <button
                className="rounded-md bg-[var(--color-action)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                onClick={handleStartClick}
                disabled={starting}
                data-testid={`start-btn-${workshopId}`}
              >
                {starting ? 'Démarrage…' : 'Démarrer l\'expérience'}
              </button>
            )}

            {/* Confirmation checkpoint */}
            {showStartButton && isStartable && confirmVisible && (
              <div className="space-y-2" data-testid={`confirm-zone-${workshopId}`}>
                <p className="text-xs text-[var(--color-sev-warning)]">
                  Cette action restaure l'état du laboratoire à partir d'un checkpoint. Confirmer ?
                </p>
                <div className="flex gap-2">
                  <button
                    className="rounded-md bg-[var(--color-action)] px-3 py-1.5 text-sm font-medium text-white"
                    onClick={handleConfirm}
                    data-testid={`confirm-start-${workshopId}`}
                  >
                    Confirmer
                  </button>
                  <button
                    className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-sm font-medium text-[var(--color-text-secondary)]"
                    onClick={() => setConfirmVisible(false)}
                    data-testid={`cancel-start-${workshopId}`}
                  >
                    Annuler
                  </button>
                </div>
              </div>
            )}

            {/* Atelier DRAFT/PLANNED : non démarrable, contenu consultable */}
            {workshopStatus !== 'READY' && (
              <p className="text-xs text-[var(--color-text-secondary)]">
                Cet atelier n'est pas encore disponible ({workshopStatus.toLowerCase()}).
              </p>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
