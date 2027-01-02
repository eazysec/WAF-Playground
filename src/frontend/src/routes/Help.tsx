// src/frontend/src/routes/Help.tsx — Page Aide et dépannage
//
// Charge GET /api/learning/faq?lang=<lang> pour la liste des articles.
// Recherche sur title + themes + summary côté client (offline-compatible).
// Article sélectionné : charge GET /api/learning/faq/{id}?lang=<lang> et rend
// le corps Markdown via SimpleMarkdown.
// Aucune dépendance vers les modules du cœur du laboratoire.

import { useState, useEffect, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { useData } from '@/hooks/useData'
import { PageHeader } from '@/components/app/PageHeader'
import { SimpleMarkdown } from '@/components/app/SimpleMarkdown'
import { cn } from '@/lib/utils'

// ── Types ──────────────────────────────────────────────────────────────────────

interface FaqArticleMeta {
  id: string
  lang: string
  lang_actual: string
  title: string
  summary: string
  audience: string[]
  themes: string[]
  status: 'DRAFT' | 'QUALIFIED'
  qualified_ref: string | null
}

interface FaqListData {
  items: FaqArticleMeta[]
}

interface FaqArticleFull extends FaqArticleMeta {
  content_md: string
}

type ArticleLoadState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'ok'; data: FaqArticleFull }
  | { status: 'error'; message: string }

// ── Normalisation recherche (NFD + suppression diacritiques) ───────────────────

function normalize(s: string): string {
  return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

// ── Simulated data (tests offline) ────────────────────────────────────────────

const _simulatedFaq: FaqListData = { items: [] }

// ── Composant principal ────────────────────────────────────────────────────────

export default function Help() {
  const { t, i18n } = useTranslation('ui')
  const lang = i18n.language === 'en' ? 'en' : 'fr'

  const [searchParams, setSearchParams] = useSearchParams()
  const [search, setSearch] = useState(searchParams.get('q') ?? '')
  const [audienceFilter, setAudienceFilter] = useState<string | null>(null)
  const [themeFilter, setThemeFilter] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(searchParams.get('id') ?? null)
  const [articleState, setArticleState] = useState<ArticleLoadState>({ status: 'idle' })

  const faqState = useData<FaqListData>(
    `/api/learning/faq?lang=${lang}`,
    _simulatedFaq,
  )

  const allItems: FaqArticleMeta[] = faqState.status === 'ok' ? faqState.data.items : []

  // ── Calcul des thèmes disponibles ──────────────────────────────────────────
  const allThemes = Array.from(
    new Set(allItems.flatMap((a) => a.themes))
  ).sort()

  // ── Filtrage ───────────────────────────────────────────────────────────────
  const q = normalize(search.trim())
  const filtered = allItems.filter((item) => {
    if (audienceFilter) {
      const aud = item.audience
      if (audienceFilter === 'learner' && !aud.includes('learner') && !aud.includes('both')) return false
      if (audienceFilter === 'admin' && !aud.includes('admin') && !aud.includes('both')) return false
      if (audienceFilter === 'both' && !aud.includes('both')) return false
    }
    if (themeFilter && !item.themes.includes(themeFilter)) return false
    if (q) {
      const inTitle = normalize(item.title).includes(q)
      const inSummary = normalize(item.summary).includes(q)
      const inThemes = item.themes.some((th) => normalize(th).includes(q))
      if (!inTitle && !inSummary && !inThemes) return false
    }
    return true
  })

  const hasFilter = search !== '' || audienceFilter !== null || themeFilter !== null

  // ── Chargement article sélectionné ────────────────────────────────────────
  const loadArticle = useCallback((id: string) => {
    setArticleState({ status: 'loading' })
    fetch(`/api/learning/faq/${encodeURIComponent(id)}?lang=${lang}`)
      .then((r) => {
        if (!r.ok) return Promise.reject(r.status)
        return r.json()
      })
      .then((data: FaqArticleFull) => setArticleState({ status: 'ok', data }))
      .catch(() =>
        setArticleState({ status: 'error', message: t('help.error_article') })
      )
  }, [lang, t])

  useEffect(() => {
    if (selectedId) {
      loadArticle(selectedId)
      setSearchParams({ id: selectedId, ...(search ? { q: search } : {}) }, { replace: true })
    } else {
      setArticleState({ status: 'idle' })
      if (search) {
        setSearchParams({ q: search }, { replace: true })
      } else {
        setSearchParams({}, { replace: true })
      }
    }
  }, [selectedId, lang]) // eslint-disable-line react-hooks/exhaustive-deps

  function selectArticle(id: string) {
    setSelectedId(id)
  }

  function resetFilters() {
    setSearch('')
    setAudienceFilter(null)
    setThemeFilter(null)
  }

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden" data-testid="help-page">
      <PageHeader
        title={t('help.title')}
        subtitle={t('help.subtitle')}
      />

      <div className="flex flex-1 min-h-0 gap-0 overflow-hidden">
        {/* ── Panneau gauche : liste des articles ─────────────────────────── */}
        <div
          className={cn(
            'flex flex-col border-r border-[var(--color-border)] bg-[var(--color-bg-surface)]',
            'w-full md:w-[440px] lg:w-[500px] shrink-0 overflow-y-auto',
            selectedId ? 'hidden md:flex' : 'flex',
          )}
          data-testid="help-article-list-panel"
        >
          {/* Recherche */}
          <div className="p-4 space-y-3 border-b border-[var(--color-border-subtle)]">
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('help.search_placeholder')}
              className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-3 py-2 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-secondary)] focus:outline-none focus:ring-1 focus:ring-[var(--color-accent)]"
              data-testid="help-search-input"
              aria-label={t('help.search_placeholder')}
            />

            {/* Filtre audience */}
            <div className="flex flex-wrap gap-1.5 items-center">
              <span className="text-xs text-[var(--color-text-secondary)]">{t('help.filter_audience')}</span>
              {(['learner', 'admin', 'both'] as const).map((aud) => (
                <button
                  key={aud}
                  onClick={() => setAudienceFilter(audienceFilter === aud ? null : aud)}
                  data-testid={`help-filter-audience-${aud}`}
                  aria-pressed={audienceFilter === aud}
                  className={cn(
                    'rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors',
                    audienceFilter === aud
                      ? 'border-[var(--color-accent)] text-[var(--color-accent)] bg-[var(--color-bg-elevated)]'
                      : 'border-[var(--color-border)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
                  )}
                >
                  {t(`help.audience_${aud}`)}
                </button>
              ))}
            </div>

            {/* Filtre thèmes — select compact pour éviter l'explosion de badges */}
            {allThemes.length > 0 && (
              <div className="flex items-center gap-2">
                <label
                  htmlFor="help-theme-select"
                  className="text-xs text-[var(--color-text-secondary)] shrink-0"
                >
                  {t('help.filter_themes')}
                </label>
                <select
                  id="help-theme-select"
                  value={themeFilter ?? ''}
                  onChange={(e) => setThemeFilter(e.target.value || null)}
                  data-testid="help-filter-theme-select"
                  className="flex-1 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-primary)] px-2 py-1 text-xs text-[var(--color-text-primary)] focus:outline-none focus:ring-1 focus:ring-[var(--color-accent)]"
                >
                  <option value="">— Tous les thèmes —</option>
                  {allThemes.map((theme) => (
                    <option key={theme} value={theme} data-testid={`help-filter-theme-${theme}`}>
                      {theme}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {hasFilter && (
              <button
                onClick={resetFilters}
                className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] underline"
                data-testid="help-reset-filters"
              >
                {t('help.reset_filters')}
              </button>
            )}
          </div>

          {/* États de chargement */}
          {faqState.status === 'loading' && (
            <div className="p-4 space-y-2" data-testid="help-loading">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-16 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" />
              ))}
            </div>
          )}

          {faqState.status === 'error' && (
            <div
              role="alert"
              className="m-4 rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
              data-testid="help-load-error"
            >
              {t('help.error_load')}
            </div>
          )}

          {/* Liste articles */}
          {faqState.status === 'ok' && (
            <>
              {filtered.length === 0 && (
                <p className="p-4 text-sm text-[var(--color-text-secondary)]" data-testid="help-empty">
                  {hasFilter ? t('help.empty_search') : t('help.empty_all')}
                </p>
              )}

              {filtered.length > 0 && (
                <ul className="divide-y divide-[var(--color-border-subtle)]" data-testid="help-article-list">
                  {filtered.map((article) => (
                    <li key={article.id}>
                      <button
                        onClick={() => selectArticle(article.id)}
                        data-testid={`help-article-${article.id}`}
                        className={cn(
                          'w-full text-left px-4 py-3 transition-colors',
                          'hover:bg-[var(--color-bg-elevated)]',
                          selectedId === article.id && 'bg-[var(--color-bg-elevated)] border-l-2 border-[var(--color-accent)]',
                        )}
                      >
                        <div className="flex items-start justify-between gap-2 mb-1">
                          <p className="text-sm font-medium text-[var(--color-text-primary)] leading-snug">
                            {article.title}
                          </p>
                          {article.status === 'QUALIFIED' && (
                            <span className="shrink-0 rounded-full border border-green-700/60 px-1.5 py-0 text-[0.6rem] text-green-400">
                              {t('help.status_qualified')}
                            </span>
                          )}
                        </div>
                        {article.summary && (
                          <p className="text-xs text-[var(--color-text-secondary)] leading-relaxed line-clamp-2">
                            {article.summary}
                          </p>
                        )}
                        {article.themes.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-1.5">
                            {article.themes.slice(0, 3).map((theme) => (
                              <span
                                key={theme}
                                className="rounded-full border border-[var(--color-border)] px-1.5 py-0 text-[0.6rem] text-[var(--color-text-secondary)]"
                              >
                                {theme}
                              </span>
                            ))}
                            {article.themes.length > 3 && (
                              <span className="rounded-full border border-[var(--color-border)] px-1.5 py-0 text-[0.6rem] text-[var(--color-text-secondary)]">
                                +{article.themes.length - 3}
                              </span>
                            )}
                          </div>
                        )}
                        {article.lang_actual !== lang && (
                          <p className="mt-1 text-[0.6rem] text-amber-400 italic">
                            {t('help.fallback_lang_notice')}
                          </p>
                        )}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>

        {/* ── Panneau droit : contenu de l'article sélectionné ────────────── */}
        <div
          className={cn(
            'flex-1 overflow-y-auto',
            !selectedId ? 'hidden md:flex md:items-center md:justify-center' : 'flex flex-col',
          )}
          data-testid="help-article-content-panel"
        >
          {!selectedId && (
            <div className="flex flex-col items-center justify-center gap-3 px-8 text-center" data-testid="help-select-prompt">
              <p className="text-sm font-medium text-[var(--color-text-primary)]">
                {t('help.select_article')}
              </p>
              <p className="text-xs text-[var(--color-text-secondary)] max-w-xs leading-relaxed">
                {t('help.subtitle')}
              </p>
            </div>
          )}

          {selectedId && (
            <div className="p-6 max-w-3xl">
              {/* Bouton retour (mobile) */}
              <button
                onClick={() => setSelectedId(null)}
                className="md:hidden mb-4 text-sm text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] underline"
                data-testid="help-back-btn"
              >
                {t('help.back_to_list')}
              </button>

              {articleState.status === 'loading' && (
                <div className="space-y-3" data-testid="help-article-loading">
                  <div className="h-6 w-2/3 animate-pulse rounded bg-[var(--color-bg-elevated)]" />
                  <div className="h-4 w-full animate-pulse rounded bg-[var(--color-bg-elevated)]" />
                  <div className="h-4 w-5/6 animate-pulse rounded bg-[var(--color-bg-elevated)]" />
                </div>
              )}

              {articleState.status === 'error' && (
                <div
                  role="alert"
                  className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
                  data-testid="help-article-error"
                >
                  {articleState.message}
                </div>
              )}

              {articleState.status === 'ok' && (
                <article data-testid="help-article-view">
                  <div className="flex flex-wrap gap-2 mb-4">
                    {articleState.data.status === 'QUALIFIED' && (
                      <span className="rounded-full border border-green-700/60 px-2 py-0.5 text-xs text-green-400">
                        {t('help.status_qualified')}
                      </span>
                    )}
                    {articleState.data.lang_actual !== lang && (
                      <span className="rounded-full border border-amber-700/60 px-2 py-0.5 text-xs text-amber-400">
                        {t('help.fallback_lang_notice')}
                      </span>
                    )}
                    {articleState.data.audience.map((aud) => (
                      <span
                        key={aud}
                        className="rounded-full border border-[var(--color-border)] px-2 py-0.5 text-xs text-[var(--color-text-secondary)]"
                      >
                        {t(`help.audience_${aud}`, { defaultValue: aud })}
                      </span>
                    ))}
                  </div>
                  <div className="prose prose-sm prose-invert max-w-none">
                    <SimpleMarkdown content={articleState.data.content_md} />
                  </div>
                </article>
              )}
            </div>
          )}
        </div>
      </div>
    </main>
  )
}
