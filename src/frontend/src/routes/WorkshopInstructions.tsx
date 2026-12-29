// src/frontend/src/routes/WorkshopInstructions.tsx — F62 : vue instructions pleine page
// Accessible via /learning/:workshopId/instructions (ouverte dans un nouvel onglet).
// Consultation uniquement : pas de bouton démarrage.

import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { apiFetch, IS_SIMULATED } from '@/lib/dataProvider'
import { SimpleMarkdown } from '@/components/app/SimpleMarkdown'

/** Extrait le workshopId depuis /learning/{id}/instructions */
function extractWorkshopId(pathname: string): string | null {
  const m = pathname.match(/^\/learning\/([^/]+)\/instructions$/i)
  return m ? m[1] : null
}

export default function WorkshopInstructions() {
  const { pathname } = useLocation()
  const workshopId = extractWorkshopId(pathname)
  const { t } = useTranslation('ui')

  const [title, setTitle] = useState<string | null>(null)
  const [content, setContent] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    if (!workshopId) return

    if (IS_SIMULATED) {
      setTitle(workshopId)
      setContent(`# ${workshopId}\n\n*Contenu de démonstration — mode simulé.*`)
      return
    }

    apiFetch<{ title: string; content_md?: string }>(
      `/api/learning/workshops/${workshopId}`,
    )
      .then((data) => {
        setTitle(data.title)
        setContent(data.content_md ?? '')
      })
      .catch((err) => setLoadError(err instanceof Error ? err.message : String(err)))
  }, [workshopId])

  return (
    <main
      className="min-h-svh bg-[var(--color-bg-primary)] px-6 py-8 max-w-3xl mx-auto"
      data-testid="instructions-view"
    >
      {/* En-tête */}
      <header className="mb-6 pb-4 border-b border-[var(--color-border)]">
        <p className="text-xs text-[var(--color-text-secondary)] mb-1">
          {t('learning.instructions_title', { ns: 'ui' })}
        </p>
        {title && (
          <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">{title}</h1>
        )}
      </header>

      {/* Corps */}
      {loadError && (
        <p className="text-sm text-[var(--color-sev-critical)]" role="alert">
          {loadError}
        </p>
      )}
      {!loadError && content === null && (
        <div
          className="h-24 animate-pulse rounded bg-[var(--color-bg-elevated)]"
          aria-label={t('common.loading', { ns: 'ui' })}
        />
      )}
      {content !== null && <SimpleMarkdown content={content} />}
    </main>
  )
}
