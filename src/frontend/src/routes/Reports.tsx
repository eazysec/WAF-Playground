// src/frontend/src/routes/Reports.tsx — Rapports (T-07-F)
// UC couverts : UC-DATA-005
//
// Liste des rapports par run. Consultation HTML inline (iframe sandbox).
// Export JSON. data_completeness explicite. Partiel → mention distincte.
// Pas de dangerouslySetInnerHTML — les rapports HTML sont affichés dans
// un iframe avec sandbox pour prévenir tout script embarqué.

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { simulatedReports } from '@/fixtures/index'

// ── Types ──────────────────────────────────────────────────────────────────────

interface ReportItem {
  run_id: string
  data_completeness: string
  html_content: string
  json_available: boolean
}

interface ReportsData {
  items: ReportItem[]
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function Reports() {
  const { t } = useTranslation(['ui', 'domains'])
  const [viewingHtml, setViewingHtml] = useState<string | null>(null)

  const reportsState = useData<ReportsData>(
    '/api/reports',
    simulatedReports as unknown as ReportsData,
  )

  return (
    <main className="flex-1 p-6 space-y-6">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('reports.title', { ns: 'ui' })}
      </h1>

      {reportsState.status === 'loading' && (
        <div
          className="h-32 animate-pulse rounded-md bg-[var(--color-bg-elevated)]"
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
        <p className="text-sm text-[var(--color-text-secondary)]" data-testid="reports-empty">
          {t('common.empty_state', { ns: 'ui' })}
        </p>
      )}

      {reportsState.status === 'ok' && reportsState.data.items.length > 0 && (
        <ul className="space-y-3" data-testid="report-list">
          {reportsState.data.items.map((report) => (
            <li
              key={report.run_id}
              className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4 space-y-3"
              data-testid={`report-${report.run_id}`}
            >
              {/* En-tête : run_id + complétude */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-xs text-[var(--color-text-secondary)]">
                  {report.run_id}
                </span>
                <span
                  className={`text-xs ${report.data_completeness === 'partial' ? 'text-yellow-400' : 'text-[var(--color-text-secondary)]'}`}
                  data-testid={`data-completeness-${report.run_id}`}
                >
                  {t('reports.completeness', {
                    ns: 'ui',
                    value: formatCompleteness(report.data_completeness, t),
                  })}
                </span>
              </div>

              {/* Indicateur visuel de complétude partielle — données incomplètes */}
              {report.data_completeness === 'partial' && (
                <p
                  className="text-xs text-yellow-400"
                  data-testid={`partial-completeness-${report.run_id}`}
                >
                  {t('reports.partial_completeness_hint', {
                    ns: 'ui',
                    defaultValue: "Certaines métriques peuvent être absentes ou inexactes.",
                  })}
                </p>
              )}

              {/* Actions */}
              <div className="flex flex-wrap gap-2">
                <button
                  className="rounded border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-1 text-xs text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
                  onClick={() =>
                    setViewingHtml(viewingHtml === report.run_id ? null : report.run_id)
                  }
                  data-testid={`view-html-btn-${report.run_id}`}
                >
                  {t('reports.view_html', { ns: 'ui' })}
                </button>
                {report.json_available && (
                  <button
                    className="rounded border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-1 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
                    onClick={() => downloadJson(report)}
                    data-testid={`export-json-btn-${report.run_id}`}
                  >
                    {t('reports.export_json', { ns: 'ui' })}
                  </button>
                )}
              </div>

              {/* Visionneuse HTML inline — iframe sandboxée, jamais dangerouslySetInnerHTML */}
              {viewingHtml === report.run_id && (
                <iframe
                  srcDoc={report.html_content}
                  sandbox="allow-same-origin"
                  title={`Rapport ${report.run_id}`}
                  className="h-64 w-full rounded border border-[var(--color-border)]"
                  data-testid={`html-viewer-${report.run_id}`}
                />
              )}
            </li>
          ))}
        </ul>
      )}
    </main>
  )
}

// ── Helpers ───────────────────────────────────────────────────────────────────

/** Traduit la valeur data_completeness pour l'affichage (évite le mélange de langues). */
function formatCompleteness(value: string, t: (key: string, opts?: object) => string): string {
  if (value === 'complete') return t('reports.completeness_complete', { defaultValue: 'Complète', ns: 'ui' })
  if (value === 'partial') return t('reports.completeness_partial', { defaultValue: 'Partielle', ns: 'ui' })
  return value
}

function downloadJson(report: ReportItem) {
  const payload = JSON.stringify(
    { run_id: report.run_id, data_completeness: report.data_completeness },
    null,
    2,
  )
  const blob = new Blob([payload], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `report-${report.run_id}.json`
  anchor.click()
  URL.revokeObjectURL(url)
}
