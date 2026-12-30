// src/frontend/src/routes/Reports.tsx — Rapports (T-07-F)
// UC couverts : UC-DATA-005
//
// Liste des rapports par run. Consultation HTML inline (iframe sandbox, chargement lazy).
// Export JSON. data_completeness explicite. Partiel → mention distincte.
// Pas de dangerouslySetInnerHTML — les rapports HTML sont affichés dans
// un iframe avec sandbox pour prévenir tout script embarqué.

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { BarChart2, Download, Eye, EyeOff } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { formatCompleteness } from '@/lib/formatCompleteness'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'

// ── Helpers ────────────────────────────────────────────────────────────────────

const PATH_LABELS: Record<string, string> = {
  A: 'WAF-actif',
  B: 'WAF-passif',
  C: 'Baseline-directe',
}
const pathLabel = (path: string | null | undefined) => (path && PATH_LABELS[path]) ?? path ?? '—'

// ── Types ──────────────────────────────────────────────────────────────────────

interface ReportItem {
  runId: string
  campaignId: string
  campaignName: string | null
  experimentId: string | null
  executionPath: string | null
  adapterType: string
  targetMode: string | null
  completedAt: string | null
  dataCompleteness: string
  htmlUrl: string
  jsonUrl: string
}

interface ReportsData {
  items: ReportItem[]
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function Reports() {
  const { t } = useTranslation(['ui', 'domains'])
  const [viewingHtml, setViewingHtml] = useState<string | null>(null)
  const [htmlContents, setHtmlContents] = useState<Record<string, string>>({})
  const [htmlLoading, setHtmlLoading] = useState<Record<string, boolean>>({})
  const [htmlError, setHtmlError] = useState<Record<string, string>>({})

  const reportsState = useData<ReportsData>('/api/reports', null)

  const toggleHtml = async (report: ReportItem) => {
    const { runId, htmlUrl } = report
    if (viewingHtml === runId) {
      setViewingHtml(null)
      return
    }
    setViewingHtml(runId)
    if (htmlContents[runId] !== undefined) return
    setHtmlLoading((prev) => ({ ...prev, [runId]: true }))
    try {
      const res = await fetch(htmlUrl)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const text = await res.text()
      setHtmlContents((prev) => ({ ...prev, [runId]: text }))
    } catch (err) {
      setHtmlError((prev) => ({ ...prev, [runId]: err instanceof Error ? err.message : String(err) }))
    } finally {
      setHtmlLoading((prev) => ({ ...prev, [runId]: false }))
    }
  }

  return (
    <main className="flex-1 flex flex-col min-h-0">
      <PageHeader
        title={t('reports.title', { ns: 'ui' })}
        subtitle={t('reports.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Rapports HTML générés après chaque run de campagne.',
        })}
      />

      <div className="p-6 space-y-4 max-w-5xl">
        {reportsState.status === 'loading' && (
          <div
            className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
            data-testid="reports-loading"
          />
        )}

        {reportsState.status === 'error' && (
          <div
            role="alert"
            className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
            data-testid="reports-error"
          >
            {reportsState.message}
          </div>
        )}

        {reportsState.status === 'ok' && reportsState.data.items.length === 0 && (
          <Panel>
            <p className="text-sm text-[var(--color-text-secondary)]" data-testid="reports-empty">
              {t('common.empty_state', { ns: 'ui' })}
            </p>
          </Panel>
        )}

        {reportsState.status === 'ok' && reportsState.data.items.length > 0 && (
          <ul className="space-y-3" data-testid="report-list">
            {reportsState.data.items.map((report) => (
              <li
                key={report.runId}
                className="min-w-0 rounded-lg border border-[var(--color-border)] overflow-hidden"
                style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
                data-testid={`report-${report.runId}`}
              >
                <div className="p-4 space-y-3">
                  {/* En-tête : identité du run + complétude */}
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="space-y-0.5">
                      <span className="font-mono text-xs text-[var(--color-text-primary)]">
                        {report.runId}
                      </span>
                      {(report.campaignName || report.executionPath || report.adapterType) && (
                        <p className="text-xs text-[var(--color-text-secondary)]">
                          {[report.campaignName, pathLabel(report.executionPath), report.adapterType]
                            .filter(Boolean)
                            .join('_')}
                        </p>
                      )}
                    </div>
                    <span
                      className={`text-xs ${report.dataCompleteness === 'partial' ? 'text-yellow-400' : 'text-[var(--color-text-secondary)]'}`}
                      data-testid={`data-completeness-${report.runId}`}
                    >
                      {t('reports.completeness', {
                        ns: 'ui',
                        value: formatCompleteness(report.dataCompleteness, t),
                      })}
                    </span>
                  </div>

                  {/* Notice par état de complétude */}
                  {report.dataCompleteness === 'partial' && (
                    <p
                      className="text-xs text-yellow-400"
                      data-testid={`partial-completeness-${report.runId}`}
                    >
                      {t('reports.partial_completeness_hint', {
                        ns: 'ui',
                        defaultValue: 'Données partielles : certaines métriques peuvent être sous-estimées.',
                      })}
                    </p>
                  )}
                  {report.dataCompleteness === 'incomplete' && (
                    <p
                      className="text-xs text-[var(--color-text-secondary)]"
                      data-testid={`incomplete-completeness-${report.runId}`}
                    >
                      {t('reports.incomplete_completeness_hint', {
                        ns: 'ui',
                        defaultValue: 'Données insuffisantes sur ce run.',
                      })}
                    </p>
                  )}
                  {report.dataCompleteness === 'unknown' && (
                    <p
                      className="text-xs text-[var(--color-text-secondary)]"
                      data-testid={`unknown-completeness-${report.runId}`}
                    >
                      {t('reports.unknown_completeness_hint', {
                        ns: 'ui',
                        defaultValue: "Collecte terminée, aucune perte constatée. L'exhaustivité ne peut être garantie.",
                      })}
                    </p>
                  )}

                  {/* Actions */}
                  <div className="flex flex-wrap gap-2">
                    <Link
                      to={`/benchmark?run=${report.runId}`}
                      className="flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)] transition-colors"
                      data-testid={`benchmark-link-${report.runId}`}
                    >
                      <BarChart2 size={12} aria-hidden="true" />
                      {t('reports.view_benchmark', { ns: 'ui', defaultValue: 'Voir métriques' })}
                    </Link>
                    <button
                      className="flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)] transition-colors"
                      onClick={() => toggleHtml(report)}
                      data-testid={`view-html-btn-${report.runId}`}
                    >
                      {viewingHtml === report.runId
                        ? <><EyeOff size={12} aria-hidden="true" /> {t('reports.hide_html', { ns: 'ui', defaultValue: 'Masquer' })}</>
                        : <><Eye size={12} aria-hidden="true" /> {t('reports.view_html', { ns: 'ui' })}</>
                      }
                    </button>
                    <a
                      href={report.jsonUrl}
                      download={`report-${report.runId}.json`}
                      className="flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)] transition-colors"
                      data-testid={`export-json-btn-${report.runId}`}
                    >
                      <Download size={12} aria-hidden="true" />
                      {t('reports.export_json', { ns: 'ui' })}
                    </a>
                  </div>

                  {/* Visionneuse HTML inline — iframe sandboxée, jamais dangerouslySetInnerHTML */}
                  {viewingHtml === report.runId && (
                    htmlLoading[report.runId]
                      ? <div className="h-16 animate-pulse rounded-md bg-[var(--color-bg-elevated)]"
                             data-testid={`html-loading-${report.runId}`} />
                      : htmlError[report.runId]
                        ? <p className="text-xs text-[var(--color-sev-critical)]"
                             data-testid={`html-error-${report.runId}`}>
                            {htmlError[report.runId]}
                          </p>
                        : <iframe
                            srcDoc={htmlContents[report.runId]}
                            sandbox="allow-same-origin"
                            title={`Rapport ${report.runId}`}
                            className="h-64 w-full rounded-md border border-[var(--color-border)]"
                            data-testid={`html-viewer-${report.runId}`}
                          />
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </main>
  )
}
