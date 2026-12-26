import { useState, useEffect, useRef, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '@/lib/dataProvider'
import { PayloadLibrary, type PayloadItem } from './PayloadLibrary'
import { applyRules, useMatchReplace } from './MatchReplace'

// ─── Types API ────────────────────────────────────────────────────────────────

interface FuzzerJobCreatedResponse {
  job_id: string
  shot_count: number
}

interface FuzzerShotOut {
  run_id: string
  payload_index: number
  payload_values: Record<string, string>
  verdict: string | null
  score: number | null
  rules: string[]
  status: string
}

interface FuzzerJobResult {
  job_id: string
  status: string
  strategy: string
  shot_count: number
  verdict_stats: Record<string, number>
  shots: FuzzerShotOut[]
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const POSITION_RE = /§([^§]+)§/g

function extractPositions(template: string): string[] {
  const found: string[] = []
  let m: RegExpExecArray | null
  POSITION_RE.lastIndex = 0
  while ((m = POSITION_RE.exec(template)) !== null) {
    if (!found.includes(m[1])) found.push(m[1])
  }
  return found
}

const VERDICT_COLORS: Record<string, string> = {
  blocked:  '#ef4444',
  allowed:  '#22c55e',
  detected: '#eab308',
  unknown:  '#6b7280',
}

function VerdictBadge({ verdict }: { verdict: string | null }) {
  const v = verdict ?? 'unknown'
  return (
    <span
      className="inline-block rounded-full px-2 py-0.5 text-xs font-semibold text-white"
      style={{ backgroundColor: VERDICT_COLORS[v] ?? '#6b7280' }}
    >
      {v}
    </span>
  )
}

// ─── Props ────────────────────────────────────────────────────────────────────

interface FuzzerTabProps {
  onLibraryAdd: (payload: string) => void
  libraryPayload: string | null
}

// ─── Composant ────────────────────────────────────────────────────────────────

export function FuzzerTab({ libraryPayload }: FuzzerTabProps) {
  const { t } = useTranslation('ui')
  const { rules: mrRules } = useMatchReplace()

  // Template
  const [method, setMethod] = useState('GET')
  const [templatePath, setTemplatePath] = useState('/lab/http?id=§id§')
  const [templateBody, setTemplateBody] = useState('')

  // Stratégie
  const [strategy, setStrategy] = useState<'sniper' | 'pitchfork'>('sniper')

  // Payload lists (indexées par position)
  const [payloadLists, setPayloadLists] = useState<Record<string, string>>({})

  // État job
  const [launching, setLaunching] = useState(false)
  const [jobId, setJobId] = useState<string | null>(null)
  const [jobResult, setJobResult] = useState<FuzzerJobResult | null>(null)
  const [jobError, setJobError] = useState<string | null>(null)
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Suppression
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  // Librairie
  const [libraryOpen, setLibraryOpen] = useState(false)
  const [activePayloadPosition, setActivePayloadPosition] = useState<string | null>(null)

  // Positions détectées
  const allPositions = extractPositions(templatePath + (templateBody || ''))

  // Applique un payload reçu de la librairie
  useEffect(() => {
    if (!libraryPayload) return
    // Insère dans la liste du 1er marqueur
    if (allPositions.length > 0) {
      const pos = activePayloadPosition ?? allPositions[0]
      setPayloadLists(prev => ({
        ...prev,
        [pos]: prev[pos] ? prev[pos] + '\n' + libraryPayload : libraryPayload,
      }))
    }
  }, [libraryPayload]) // eslint-disable-line react-hooks/exhaustive-deps

  // Polling
  useEffect(() => {
    if (!jobId) return
    pollingRef.current = setInterval(async () => {
      try {
        const result = await apiFetch<FuzzerJobResult>(`/api/playground/fuzzer/jobs/${jobId}`)
        setJobResult(result)
        if (result.status === 'COMPLETED') {
          if (pollingRef.current) clearInterval(pollingRef.current)
          pollingRef.current = null
        }
      } catch { /* ignore */ }
    }, 2000)
    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current)
        pollingRef.current = null
      }
    }
  }, [jobId])

  const getPayloadListForPosition = (pos: string): string[] => {
    return (payloadLists[pos] || '').split('\n').map(l => l.trim()).filter(Boolean)
  }

  const canLaunch = useCallback(() => {
    if (!templatePath.trim() || launching) return false
    if (allPositions.length === 0) return false
    if (strategy === 'sniper') {
      return allPositions.some(p => getPayloadListForPosition(p).length > 0)
    } else {
      return allPositions.every(p => getPayloadListForPosition(p).length > 0)
    }
  }, [templatePath, launching, allPositions, strategy, payloadLists]) // eslint-disable-line react-hooks/exhaustive-deps

  async function handleLaunch() {
    if (!canLaunch()) return
    setLaunching(true)
    setJobError(null)
    setJobResult(null)
    setJobId(null)

    const positions = allPositions
    const lists = positions.map(p => getPayloadListForPosition(p))

    // Appliquer les règles M&R sur chaque payload (scope 'body')
    const transformedLists = lists.map(list =>
      list.map(payload => applyRules(payload, mrRules, 'body'))
    )

    try {
      const resp = await apiFetch<FuzzerJobCreatedResponse>('/api/playground/fuzzer/jobs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          strategy,
          method,
          path: templatePath.trim(),
          body: templateBody.trim() || null,
          positions,
          payload_lists: transformedLists,
        }),
      })
      setJobId(resp.job_id)
    } catch (e) {
      setJobError(e instanceof Error ? e.message : 'Erreur lors du lancement')
    } finally {
      setLaunching(false)
    }
  }

  async function handleDelete() {
    if (!jobId) return
    setDeleting(true)
    try {
      await apiFetch(`/api/playground/fuzzer/jobs/${jobId}`, { method: 'DELETE' })
      setJobId(null)
      setJobResult(null)
      setConfirmDelete(false)
    } catch (e) {
      setJobError(e instanceof Error ? e.message : 'Erreur lors de la suppression')
    } finally {
      setDeleting(false)
    }
  }

  function handleLibrarySendToFuzzer(payload: PayloadItem) {
    const pos = activePayloadPosition ?? allPositions[0] ?? null
    if (pos) {
      setPayloadLists(prev => ({
        ...prev,
        [pos]: prev[pos] ? prev[pos] + '\n' + payload.value : payload.value,
      }))
    }
    setLibraryOpen(false)
  }

  const pitchforkMinCount = strategy === 'pitchfork' && allPositions.length > 0
    ? Math.min(...allPositions.map(p => getPayloadListForPosition(p).length))
    : null

  const pitchforkUneven = strategy === 'pitchfork' && allPositions.length > 0 &&
    new Set(allPositions.map(p => getPayloadListForPosition(p).length)).size > 1

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-4" data-testid="fuzzer-tab">
      {/* ── Template de requête ──────────────────────────────────────────── */}
      <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
        <div className="flex items-center justify-between">
          <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
            {t('fuzzer.template_title')}
          </p>
          <button
            type="button"
            onClick={() => setLibraryOpen(true)}
            className="text-xs text-[var(--color-accent)] hover:underline"
            data-testid="fuzzer-library-btn"
          >
            {t('fuzzer.library_btn')}
          </button>
        </div>

        <p className="text-xs text-[var(--color-text-secondary)]">{t('fuzzer.positions_hint')}</p>

        <div className="flex gap-2">
          <select
            value={method}
            onChange={e => setMethod(e.target.value)}
            className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1.5 text-sm text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] shrink-0"
          >
            {['GET', 'POST', 'PUT', 'DELETE', 'PATCH'].map(m => <option key={m}>{m}</option>)}
          </select>
          <input
            type="text"
            value={templatePath}
            onChange={e => setTemplatePath(e.target.value)}
            placeholder="/lab/http?id=§id§"
            className="flex-1 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] font-mono"
            data-testid="fuzzer-template-path"
          />
        </div>

        {['POST', 'PUT', 'PATCH'].includes(method) && (
          <div>
            <label className="block text-xs text-[var(--color-text-secondary)] mb-1">Corps</label>
            <textarea
              value={templateBody}
              onChange={e => setTemplateBody(e.target.value)}
              rows={3}
              placeholder='{"id": "§id§"}'
              className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs font-mono text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] resize-y"
              data-testid="fuzzer-template-body"
            />
          </div>
        )}

        {allPositions.length === 0 && templatePath.trim() && (
          <p className="text-xs text-yellow-400">{t('fuzzer.no_positions')}</p>
        )}
        {allPositions.length > 0 && (
          <div className="text-xs text-[var(--color-text-secondary)]">
            Positions détectées :{' '}
            {allPositions.map(p => (
              <code key={p} className="bg-[var(--color-bg-elevated)] px-1 rounded mr-1">§{p}§</code>
            ))}
          </div>
        )}
      </div>

      {/* ── Stratégie ────────────────────────────────────────────────────── */}
      <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
        <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
          {t('fuzzer.strategy_label')}
        </p>
        <div className="flex items-center gap-4">
          <label className="flex items-center gap-1.5 text-sm cursor-pointer">
            <input
              type="radio"
              name="strategy"
              value="sniper"
              checked={strategy === 'sniper'}
              onChange={() => setStrategy('sniper')}
              data-testid="fuzzer-strategy-sniper"
            />
            {t('fuzzer.strategy_sniper')}
          </label>
          <label className="flex items-center gap-1.5 text-sm cursor-pointer">
            <input
              type="radio"
              name="strategy"
              value="pitchfork"
              checked={strategy === 'pitchfork'}
              onChange={() => setStrategy('pitchfork')}
              data-testid="fuzzer-strategy-pitchfork"
            />
            {t('fuzzer.strategy_pitchfork')}
          </label>
        </div>
      </div>

      {/* ── Listes de payloads ──────────────────────────────────────────── */}
      {allPositions.length > 0 && (
        <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-4">
          {(strategy === 'sniper' ? [allPositions[0]] : allPositions).map(pos => (
            <div key={pos} className="space-y-1">
              <label className="block text-xs font-semibold text-[var(--color-text-secondary)]">
                {t('fuzzer.payload_list_label')} — <code className="font-mono">§{pos}§</code>
              </label>
              <textarea
                value={payloadLists[pos] ?? ''}
                onChange={e => {
                  setActivePayloadPosition(pos)
                  setPayloadLists(prev => ({ ...prev, [pos]: e.target.value }))
                }}
                onFocus={() => setActivePayloadPosition(pos)}
                rows={5}
                placeholder={"payload1\npayload2\n' OR 1=1--"}
                className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs font-mono text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] resize-y"
                data-testid={`fuzzer-payload-list-${pos}`}
              />
              <p className="text-xs text-[var(--color-text-secondary)]">
                {getPayloadListForPosition(pos).length} payload(s)
              </p>
            </div>
          ))}

          {pitchforkUneven && pitchforkMinCount != null && (
            <p className="text-xs text-yellow-400">
              {t('fuzzer.pitchfork_warning', { min: pitchforkMinCount })}
            </p>
          )}

          {/* Bouton Lancer */}
          <div className="flex items-center gap-3 pt-1">
            <button
              type="button"
              onClick={handleLaunch}
              disabled={!canLaunch()}
              className="rounded-md bg-[var(--color-action)] px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-40 disabled:cursor-not-allowed"
              data-testid="fuzzer-launch"
            >
              {launching ? t('fuzzer.launching') : t('fuzzer.launch')}
            </button>
            {jobId && !jobResult && (
              <span className="text-xs text-[var(--color-text-secondary)] animate-pulse">
                {t('fuzzer.job_pending')}
              </span>
            )}
          </div>
        </div>
      )}

      {jobError && (
        <p role="alert" className="text-xs text-[var(--color-sev-critical)]">
          {jobError}
        </p>
      )}

      {/* ── Résultats ────────────────────────────────────────────────────── */}
      {jobResult && (
        <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
              {t('fuzzer.results_title')}
            </p>
            <span className="text-xs text-[var(--color-text-secondary)]">
              {jobResult.status} — {jobResult.shot_count} shots
            </span>
          </div>

          {/* Stats */}
          <div className="flex flex-wrap gap-3">
            {Object.entries(jobResult.verdict_stats).map(([v, count]) => (
              <div key={v} className="flex items-center gap-1.5">
                <VerdictBadge verdict={v} />
                <span className="text-xs text-[var(--color-text-secondary)]">× {count}</span>
              </div>
            ))}
          </div>

          {/* Tableau */}
          <div className="overflow-x-auto">
            <table className="w-full text-xs" data-testid="fuzzer-results-table">
              <thead>
                <tr className="border-b border-[var(--color-border)]">
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">
                    {t('fuzzer.col_payload')}
                  </th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">
                    {t('fuzzer.col_verdict')}
                  </th>
                  <th className="px-2 py-1.5 text-left font-medium text-[var(--color-text-secondary)]">
                    {t('fuzzer.col_rules')}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {jobResult.shots.map(shot => (
                  <tr key={shot.run_id}>
                    <td className="px-2 py-2 font-mono text-[var(--color-text-primary)] max-w-[200px]">
                      {Object.entries(shot.payload_values).map(([k, v]) => (
                        <div key={k} className="truncate" title={v}>
                          <span className="text-[var(--color-text-secondary)]">{k}=</span>{v}
                        </div>
                      ))}
                    </td>
                    <td className="px-2 py-2">
                      <VerdictBadge verdict={shot.verdict} />
                    </td>
                    <td className="px-2 py-2 font-mono text-[var(--color-text-secondary)]">
                      {shot.rules.join(', ') || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Suppression */}
          {jobResult.status === 'COMPLETED' && (
            <div className="flex items-center gap-2 pt-1">
              {confirmDelete ? (
                <>
                  <button
                    type="button"
                    onClick={handleDelete}
                    disabled={deleting}
                    className="text-xs text-[var(--color-sev-critical)] hover:underline disabled:opacity-40"
                  >
                    {t('fuzzer.delete_confirm')}
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(false)}
                    className="text-xs text-[var(--color-text-secondary)] hover:underline"
                  >
                    {t('fuzzer.delete_cancel')}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)] hover:underline"
                  data-testid="fuzzer-delete-job"
                >
                  {t('fuzzer.delete_job')}
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {/* Librairie */}
      <PayloadLibrary
        open={libraryOpen}
        onClose={() => setLibraryOpen(false)}
        onSendToPlayground={(_p) => { setLibraryOpen(false) }}
        onSendToFuzzer={handleLibrarySendToFuzzer}
        fuzzerOpen={true}
      />
    </div>
  )
}
