import { useState, useEffect, useCallback, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '@/lib/dataProvider'

// ─── Types ────────────────────────────────────────────────────────────────────

export interface PayloadItem {
  id: string
  name: string
  value: string
  description: string
  expected_crs: 'blocked' | 'detected' | 'allowed'
  min_paranoia_level: number
  crs_rules: string[]
}

interface PayloadCategory {
  id: string
  name: string
  payloads: PayloadItem[]
}

interface PayloadLibraryData {
  categories: PayloadCategory[]
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const VERDICT_COLORS: Record<string, string> = {
  blocked:  '#ef4444',
  detected: '#eab308',
  allowed:  '#22c55e',
}

function VerdictBadge({ verdict }: { verdict: string }) {
  return (
    <span
      className="inline-block rounded-full px-2 py-0.5 text-xs font-semibold text-white"
      style={{ backgroundColor: VERDICT_COLORS[verdict] ?? '#6b7280' }}
    >
      {verdict}
    </span>
  )
}

// ─── Composant ────────────────────────────────────────────────────────────────

interface PayloadLibraryProps {
  open: boolean
  onClose: () => void
  onSendToPlayground: (payload: PayloadItem) => void
  onSendToFuzzer: (payload: PayloadItem) => void
  fuzzerOpen: boolean
  /** 'modal' (par défaut) : overlay plein écran. 'panel' : colonne inline sans overlay. */
  variant?: 'modal' | 'panel'
}

export function PayloadLibrary({
  open,
  onClose,
  onSendToPlayground,
  onSendToFuzzer,
  fuzzerOpen,
  variant = 'modal',
}: PayloadLibraryProps) {
  const { t } = useTranslation('ui')
  const [data, setData] = useState<PayloadLibraryData | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [activeCategory, setActiveCategory] = useState(0)
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([])

  // Chargement des payloads
  useEffect(() => {
    if (!open) return
    setLoading(true)
    setError(null)
    apiFetch<PayloadLibraryData>('/api/playground/payloads')
      .then(d => { setData(d); setLoading(false) })
      .catch(() => { setError('Impossible de charger la librairie.'); setLoading(false) })
  }, [open])

  // Fermeture sur Escape
  useEffect(() => {
    if (!open) return
    const handler = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', handler)
    return () => document.removeEventListener('keydown', handler)
  }, [open, onClose])

  const handleTabKeyDown = useCallback((e: React.KeyboardEvent, idx: number, total: number) => {
    if (e.key === 'ArrowRight') {
      const next = (idx + 1) % total
      setActiveCategory(next)
      tabRefs.current[next]?.focus()
    } else if (e.key === 'ArrowLeft') {
      const prev = (idx - 1 + total) % total
      setActiveCategory(prev)
      tabRefs.current[prev]?.focus()
    }
  }, [])

  if (!open) return null

  const categories = data?.categories ?? []
  const currentPayloads = categories[activeCategory]?.payloads ?? []

  // ── Contenu partagé ──────────────────────────────────────────────────────────

  const header = (
    <div className="flex items-center justify-between px-5 py-3 border-b border-[var(--color-border)] shrink-0">
      <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
        {t('library.title')}
      </h2>
      <button
        type="button"
        onClick={onClose}
        className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] px-2 py-1 rounded"
        data-testid="payload-library-close"
      >
        {t('library.close')} ✕
      </button>
    </div>
  )

  const body = (
    <>
      {loading && (
        <div className="flex-1 flex items-center justify-center p-8 text-sm text-[var(--color-text-secondary)]">
          {t('library.loading')}
        </div>
      )}

      {error && (
        <div className="flex-1 flex items-center justify-center p-8 text-sm text-red-400">
          {error}
        </div>
      )}

      {!loading && !error && data && (
        <>
          {/* Tabs catégories */}
          <div
            className="flex gap-0 overflow-x-auto border-b border-[var(--color-border)] shrink-0"
            role="tablist"
            aria-label="Catégories OWASP"
          >
            {categories.map((cat, idx) => (
              <button
                key={cat.id}
                ref={el => { tabRefs.current[idx] = el }}
                type="button"
                role="tab"
                aria-selected={activeCategory === idx}
                onClick={() => setActiveCategory(idx)}
                onKeyDown={e => handleTabKeyDown(e, idx, categories.length)}
                className={`px-3 py-2 text-xs font-medium border-b-2 whitespace-nowrap transition-colors ${
                  activeCategory === idx
                    ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                    : 'border-transparent text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
                }`}
                data-testid={`library-tab-${cat.id}`}
              >
                {cat.id} — {cat.name}
              </button>
            ))}
          </div>

          {/* Liste des payloads */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {currentPayloads.length === 0 ? (
              <p className="text-xs text-[var(--color-text-secondary)] italic">{t('library.empty')}</p>
            ) : (
              currentPayloads.map(payload => (
                <div
                  key={payload.id}
                  className="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3 space-y-2"
                  data-testid={`library-payload-${payload.id}`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-[var(--color-text-primary)] mb-0.5">
                        {payload.name}
                      </div>
                      <code className="text-xs font-mono text-[var(--color-text-secondary)] break-all">
                        {payload.value}
                      </code>
                    </div>
                    <VerdictBadge verdict={payload.expected_crs} />
                  </div>

                  <p className="text-xs text-[var(--color-text-secondary)]">{payload.description}</p>

                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-[var(--color-text-secondary)]">
                    <span>
                      <span className="font-medium">{t('library.field_min_pl')}</span> : {payload.min_paranoia_level}
                    </span>
                    {payload.crs_rules.length > 0 && (
                      <span>
                        <span className="font-medium">{t('library.field_rules')}</span> :{' '}
                        {payload.crs_rules.join(', ')}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => onSendToPlayground(payload)}
                      className="rounded border border-[var(--color-accent)] px-2.5 py-1 text-xs font-medium text-[var(--color-accent)] hover:bg-[var(--color-bg-primary)]"
                      data-testid={`library-send-playground-${payload.id}`}
                    >
                      {t('library.send_to_playground')}
                    </button>
                    <button
                      type="button"
                      onClick={() => onSendToFuzzer(payload)}
                      disabled={!fuzzerOpen}
                      title={!fuzzerOpen ? t('library.fuzzer_unavailable') : undefined}
                      className="rounded border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-primary)] disabled:opacity-40 disabled:cursor-not-allowed"
                      data-testid={`library-send-fuzzer-${payload.id}`}
                    >
                      {t('library.send_to_fuzzer')}
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </>
      )}
    </>
  )

  // ── Mode panel inline (colonne latérale) ─────────────────────────────────────

  if (variant === 'panel') {
    return (
      <div
        className="flex flex-col h-full bg-[var(--color-bg-primary)] border-l border-[var(--color-border)] min-h-0"
        data-testid="payload-library-modal"
      >
        {header}
        {body}
      </div>
    )
  }

  // ── Mode modal (overlay plein écran) ─────────────────────────────────────────

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center"
      data-testid="payload-library-modal"
    >
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/60"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Modal */}
      <div className="relative z-10 w-full max-w-3xl max-h-[85vh] flex flex-col rounded-xl border border-[var(--color-border)] bg-[var(--color-bg-primary)] shadow-2xl">
        {header}
        {body}
      </div>
    </div>
  )
}
