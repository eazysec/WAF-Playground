// src/frontend/src/components/benchmark/RunSelector.tsx
// F86 — Dialog de sélection de run pour le Benchmark autonome.
//
// 3 onglets :
//   A. Analyse individuelle : liste filtrée, clic → onSelectRun
//   B. Comparaison libre : 2 sélecteurs, bouton Comparer → onSelectFreeCompare
//   C. Expérience A/B/C : groupby experimentId, clic → onSelectExperiment

import { useState, useEffect, useCallback, useRef } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import * as Tabs from '@radix-ui/react-tabs'
import { useTranslation } from 'react-i18next'

// ── Types ──────────────────────────────────────────────────────────────────────

export interface ReportItem {
  runId: string
  campaignId: string
  campaignName: string | null
  experimentId: string | null
  executionPath: string | null
  adapterType: string
  targetMode: string | null
  completedAt: string | null
  dataCompleteness: string
  snapshotSummary: { paranoiaLevel: number | null; crsVersion: string | null; wafMode: string | null } | null
}

interface Props {
  currentRunId?: string
  onSelectRun: (runId: string) => void
  onSelectFreeCompare: (runA: string, runB: string) => void
  onSelectExperiment: (experimentId: string) => void
  onSelectMultiRuns?: (runIds: string[]) => void
}

// ── Helpers ────────────────────────────────────────────────────────────────────

const WAF_LABELS: Record<string, string> = {
  'modsecurity-crs': 'ModSecurity',
  'coraza-crs': 'Coraza',
  'none': 'Baseline',
  'no-waf': 'Sans WAF',
}

function wafLabel(adapterType: string | null | undefined): string {
  if (!adapterType) return '—'
  return WAF_LABELS[adapterType] ?? adapterType
}

function completenessLabel(val: string): string {
  const map: Record<string, string> = {
    complete: 'Complète',
    partial: 'Partielle',
    incomplete: 'Incomplète',
    unknown: 'Indet.',
  }
  return map[val] ?? val
}

function formatDate(iso: string | null): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
  } catch {
    return iso
  }
}

// ── Composant principal ────────────────────────────────────────────────────────

export function RunSelector({ currentRunId, onSelectRun, onSelectFreeCompare, onSelectExperiment, onSelectMultiRuns }: Props) {
  const { t } = useTranslation(['ui'])
  const [open, setOpen] = useState(false)

  const buttonLabel = currentRunId
    ? t('benchmark.change_analysis', { ns: 'ui' })
    : t('benchmark.select_analysis', { ns: 'ui' })

  return (
    <>
      <button
        data-testid="run-selector-open"
        onClick={() => setOpen(true)}
        className="inline-flex items-center gap-1.5 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-hover)] transition-colors"
      >
        {buttonLabel}
      </button>

      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-black/50" />
          <Dialog.Content
            data-testid="run-selector-dialog"
            className="fixed z-50 left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-2xl rounded-xl border border-[var(--color-border)] bg-[var(--color-bg-primary)] shadow-xl max-h-[85vh] flex flex-col"
          >
            <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--color-border)]">
              <Dialog.Title className="text-sm font-semibold text-[var(--color-text-primary)]">
                {buttonLabel}
              </Dialog.Title>
              <Dialog.Close className="text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]">
                ✕
              </Dialog.Close>
            </div>

            <RunSelectorTabs
              onSelectRun={(id) => { setOpen(false); onSelectRun(id) }}
              onSelectFreeCompare={(a, b) => { setOpen(false); onSelectFreeCompare(a, b) }}
              onSelectExperiment={(id) => { setOpen(false); onSelectExperiment(id) }}
              onSelectMultiRuns={onSelectMultiRuns ? (ids) => { setOpen(false); onSelectMultiRuns(ids) } : undefined}
            />
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </>
  )
}

// ── Contenu du dialog ─────────────────────────────────────────────────────────

function RunSelectorTabs({
  onSelectRun,
  onSelectFreeCompare,
  onSelectExperiment,
  onSelectMultiRuns,
}: {
  onSelectRun: (id: string) => void
  onSelectFreeCompare: (a: string, b: string) => void
  onSelectExperiment: (id: string) => void
  onSelectMultiRuns?: (ids: string[]) => void
}) {
  const { t } = useTranslation(['ui'])
  const [items, setItems] = useState<ReportItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Filtres onglet A
  const [adapterFilter, setAdapterFilter] = useState('')
  const [pathFilter, setPathFilter] = useState('')
  const [nameFilter, setNameFilter] = useState('')
  const searchRef = useRef<HTMLInputElement>(null)

  const fetchItems = useCallback(
    async (adapter: string, path: string, name: string) => {
      setLoading(true)
      setError(null)
      try {
        const params = new URLSearchParams({ limit: '100' })
        if (adapter) params.set('adapter_type', adapter)
        if (path) params.set('execution_path', path)
        if (name) params.set('campaign_name', name)
        const resp = await fetch(`/api/reports?${params}`)
        if (!resp.ok) throw new Error(`Erreur ${resp.status}`)
        const data = await resp.json()
        setItems((data as { items: ReportItem[] }).items)
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Erreur inconnue')
      } finally {
        setLoading(false)
      }
    },
    [],
  )

  useEffect(() => {
    fetchItems(adapterFilter, pathFilter, nameFilter)
  }, [fetchItems, adapterFilter, pathFilter, nameFilter])

  // Après chargement, diriger le focus vers l'input search plutôt que laisser
  // Radix focus-scope ré-asserter vers le premier <select> (ce qui l'ouvre automatiquement
  // sur Chromium/Linux lorsqu'un élément est focusé programmatiquement).
  useEffect(() => {
    if (!loading && !error) {
      requestAnimationFrame(() => searchRef.current?.focus())
    }
  }, [loading, error])

  const handleAdapterChange = (val: string) => setAdapterFilter(val === 'all' ? '' : val)
  const handlePathChange = (val: string) => setPathFilter(val === 'all' ? '' : val)

  return (
    <Tabs.Root defaultValue="individual" className="flex flex-col flex-1 min-h-0">
      <Tabs.List className="flex border-b border-[var(--color-border)] px-6 gap-1 flex-shrink-0">
        <Tabs.Trigger
          value="individual"
          data-testid="run-selector-tab-individual"
          className="px-3 py-2.5 text-xs font-medium text-[var(--color-text-secondary)] border-b-2 border-transparent data-[state=active]:border-[var(--color-accent)] data-[state=active]:text-[var(--color-text-primary)]"
        >
          {t('benchmark.tab_individual', { ns: 'ui' })}
        </Tabs.Trigger>
        <Tabs.Trigger
          value="free-compare"
          data-testid="run-selector-tab-free-compare"
          className="px-3 py-2.5 text-xs font-medium text-[var(--color-text-secondary)] border-b-2 border-transparent data-[state=active]:border-[var(--color-accent)] data-[state=active]:text-[var(--color-text-primary)]"
        >
          {t('benchmark.tab_free_compare', { ns: 'ui' })}
        </Tabs.Trigger>
        <Tabs.Trigger
          value="experiment"
          data-testid="run-selector-tab-experiment"
          className="px-3 py-2.5 text-xs font-medium text-[var(--color-text-secondary)] border-b-2 border-transparent data-[state=active]:border-[var(--color-accent)] data-[state=active]:text-[var(--color-text-primary)]"
        >
          {t('benchmark.tab_experiment', { ns: 'ui' })}
        </Tabs.Trigger>
        {onSelectMultiRuns && (
          <Tabs.Trigger
            value="multi-runs"
            data-testid="run-selector-tab-multi-runs"
            className="px-3 py-2.5 text-xs font-medium text-[var(--color-text-secondary)] border-b-2 border-transparent data-[state=active]:border-[var(--color-accent)] data-[state=active]:text-[var(--color-text-primary)]"
          >
            Multi-runs
          </Tabs.Trigger>
        )}
      </Tabs.List>

      {loading && (
        <div className="p-6 flex items-center justify-center">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-[var(--color-accent)] border-t-transparent" />
        </div>
      )}

      {error && !loading && (
        <div role="alert" className="m-4 rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]">
          {error}
        </div>
      )}

      {!loading && !error && (
        <div data-testid="run-selector-loaded" className="flex flex-col flex-1 min-h-0 overflow-hidden">
          <Tabs.Content value="individual" className="flex flex-col flex-1 min-h-0">
            {/* Filtres */}
            <div className="flex gap-2 px-6 py-3 flex-shrink-0 border-b border-[var(--color-border)]">
              <select
                data-testid="filter-adapter-type"
                value={adapterFilter || 'all'}
                onChange={(e) => handleAdapterChange(e.target.value)}
                className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
                aria-label="Filtrer par moteur"
              >
                <option value="all">Tous les moteurs</option>
                <option value="modsecurity-crs">ModSecurity</option>
                <option value="coraza-crs">Coraza</option>
                <option value="none">Baseline</option>
              </select>
              <select
                value={pathFilter || 'all'}
                onChange={(e) => handlePathChange(e.target.value)}
                className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
                aria-label="Filtrer par chemin"
              >
                <option value="all">Tous les chemins</option>
                <option value="A">Chemin A</option>
                <option value="B">Chemin B</option>
                <option value="C">Chemin C (baseline)</option>
              </select>
              <input
                ref={searchRef}
                type="search"
                placeholder="Rechercher une campagne…"
                value={nameFilter}
                onChange={(e) => setNameFilter(e.target.value)}
                className="flex-1 rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)] placeholder:text-[var(--color-text-secondary)]"
                aria-label="Rechercher par nom de campagne"
              />
            </div>

            {/* Liste */}
            <div className="overflow-y-auto flex-1 p-2">
              {items.length === 0 ? (
                <p className="text-xs text-[var(--color-text-secondary)] p-4 text-center">
                  Aucun résultat pour ces filtres.
                </p>
              ) : (
                items.map((item) => (
                  <RunItemRow
                    key={item.runId}
                    item={item}
                    onClick={() => onSelectRun(item.runId)}
                  />
                ))
              )}
            </div>
          </Tabs.Content>

          <Tabs.Content value="free-compare" className="flex flex-col flex-1 min-h-0">
            <FreeCompareTab items={items} onCompare={onSelectFreeCompare} />
          </Tabs.Content>

          <Tabs.Content value="experiment" className="flex flex-col flex-1 min-h-0">
            <ExperimentTab items={items} onSelect={onSelectExperiment} />
          </Tabs.Content>

          {onSelectMultiRuns && (
            <Tabs.Content value="multi-runs" className="flex flex-col flex-1 min-h-0">
              <MultiRunsTab items={items} onAnalyze={onSelectMultiRuns} />
            </Tabs.Content>
          )}
        </div>
      )}
    </Tabs.Root>
  )
}

// ── Item de liste (onglet A) ───────────────────────────────────────────────────

function RunItemRow({ item, onClick }: { item: ReportItem; onClick: () => void }) {
  const snap = item.snapshotSummary
  return (
    <button
      data-testid={`run-item-${item.runId}`}
      onClick={onClick}
      className="w-full text-left rounded-md p-3 hover:bg-[var(--color-bg-hover)] transition-colors flex flex-col gap-0.5"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-[var(--color-text-primary)] truncate">
          {item.campaignName ?? '—'}
        </span>
        <span className="text-[10px] text-[var(--color-text-secondary)] whitespace-nowrap">
          {formatDate(item.completedAt)}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-[10px] text-[var(--color-text-secondary)]">
        <span>{wafLabel(item.adapterType)}</span>
        {item.executionPath && <span>Chemin {item.executionPath}</span>}
        {item.targetMode && <span>{item.targetMode}</span>}
        <span>{completenessLabel(item.dataCompleteness)}</span>
        {snap && snap.paranoiaLevel != null && <span>PL{snap.paranoiaLevel}</span>}
        {snap && snap.crsVersion && <span>CRS {snap.crsVersion}</span>}
        {snap && snap.wafMode && <span>{snap.wafMode}</span>}
      </div>
    </button>
  )
}

// ── Onglet B : comparaison libre ───────────────────────────────────────────────

function FreeCompareTab({
  items,
  onCompare,
}: {
  items: ReportItem[]
  onCompare: (a: string, b: string) => void
}) {
  const [runA, setRunA] = useState('')
  const [runB, setRunB] = useState('')
  const canCompare = runA && runB && runA !== runB

  return (
    <div className="p-6 flex flex-col gap-4 overflow-y-auto flex-1">
      <p className="text-xs text-[var(--color-text-secondary)]">
        Choisissez 2 runs issus de campagnes différentes ou du même moteur pour les comparer côte à côte.
      </p>

      <div className="space-y-3">
        <div className="space-y-1">
          <label className="text-xs font-medium text-[var(--color-text-primary)]">Run A</label>
          <select
            value={runA}
            onChange={(e) => setRunA(e.target.value)}
            className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs text-[var(--color-text-primary)]"
            aria-label="Run A"
          >
            <option value="">— Sélectionner un run —</option>
            {items.map((item) => (
              <option key={item.runId} value={item.runId}>
                {item.campaignName} · {wafLabel(item.adapterType)} · {item.executionPath ?? '?'} · {formatDate(item.completedAt)}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label className="text-xs font-medium text-[var(--color-text-primary)]">Run B</label>
          <select
            value={runB}
            onChange={(e) => setRunB(e.target.value)}
            className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs text-[var(--color-text-primary)]"
            aria-label="Run B"
          >
            <option value="">— Sélectionner un run —</option>
            {items.map((item) => (
              <option key={item.runId} value={item.runId}>
                {item.campaignName} · {wafLabel(item.adapterType)} · {item.executionPath ?? '?'} · {formatDate(item.completedAt)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <button
        data-testid="run-selector-compare-btn"
        disabled={!canCompare}
        onClick={() => canCompare && onCompare(runA, runB)}
        className="self-start rounded-md bg-[var(--color-accent)] px-4 py-2 text-xs font-medium text-white disabled:opacity-40 disabled:cursor-not-allowed hover:opacity-90 transition-opacity"
      >
        Comparer
      </button>
    </div>
  )
}

// ── Onglet C : expériences A/B/C ──────────────────────────────────────────────

function ExperimentTab({
  items,
  onSelect,
}: {
  items: ReportItem[]
  onSelect: (experimentId: string) => void
}) {
  // Grouper par experimentId — uniquement les groupes avec ≥ 2 items terminaux
  const groups = new Map<string, ReportItem[]>()
  for (const item of items) {
    if (!item.experimentId) continue
    const g = groups.get(item.experimentId) ?? []
    g.push(item)
    groups.set(item.experimentId, g)
  }
  const validGroups = [...groups.entries()].filter(([, runs]) => runs.length >= 2)

  if (validGroups.length === 0) {
    return (
      <div className="p-6 text-center">
        <p className="text-xs text-[var(--color-text-secondary)]">
          Aucune expérience avec au moins 2 runs terminaux. Lancez une expérience depuis Campagnes.
        </p>
      </div>
    )
  }

  return (
    <div className="overflow-y-auto flex-1 p-2">
      {validGroups.map(([experimentId, runs]) => (
        <button
          key={experimentId}
          data-testid={`exp-group-${experimentId}`}
          onClick={() => onSelect(experimentId)}
          className="w-full text-left rounded-md p-3 hover:bg-[var(--color-bg-hover)] transition-colors space-y-1"
        >
          <div className="text-xs font-medium text-[var(--color-text-primary)]">
            {runs[0]?.campaignName ?? experimentId}
          </div>
          <div className="flex flex-wrap gap-2">
            {runs.map((run) => (
              <span
                key={run.runId}
                className="rounded bg-[var(--color-bg-elevated)] px-2 py-0.5 text-[10px] text-[var(--color-text-secondary)]"
              >
                {run.executionPath ?? '?'} · {wafLabel(run.adapterType)} · {completenessLabel(run.dataCompleteness)}
              </span>
            ))}
          </div>
        </button>
      ))}
    </div>
  )
}

// ── Onglet D : analyse multi-runs ─────────────────────────────────────────────

const MAX_MULTI_RUNS = 8

function MultiRunsTab({
  items,
  onAnalyze,
}: {
  items: ReportItem[]
  onAnalyze: (ids: string[]) => void
}) {
  const [selected, setSelected] = useState<string[]>([])

  function toggle(runId: string) {
    setSelected((prev) => {
      if (prev.includes(runId)) return prev.filter((id) => id !== runId)
      if (prev.length >= MAX_MULTI_RUNS) return prev
      return [...prev, runId]
    })
  }

  const tooMany = selected.length > MAX_MULTI_RUNS
  const canAnalyze = selected.length >= 2 && !tooMany

  return (
    <div className="flex flex-col flex-1 min-h-0">
      <div className="px-6 py-3 flex-shrink-0 border-b border-[var(--color-border)] flex items-center justify-between gap-3">
        <p className="text-xs text-[var(--color-text-secondary)]">
          Sélectionnez 2 à {MAX_MULTI_RUNS} runs pour comparer leurs métriques.
          Sélectionnés : {selected.length}
        </p>
        <button
          data-testid="run-selector-multirun-analyze-btn"
          disabled={!canAnalyze}
          onClick={() => canAnalyze && onAnalyze(selected)}
          className="rounded-md bg-[var(--color-accent)] px-4 py-2 text-xs font-medium text-white disabled:opacity-40 disabled:cursor-not-allowed hover:opacity-90 transition-opacity whitespace-nowrap"
        >
          Analyser ({selected.length})
        </button>
      </div>

      {tooMany && (
        <p
          className="mx-6 mt-2 text-xs text-[var(--color-sev-critical)]"
          data-testid="multirun-too-many-alert"
        >
          Maximum {MAX_MULTI_RUNS} runs sélectionnables.
        </p>
      )}

      <div className="overflow-y-auto flex-1 p-2">
        {items.length === 0 ? (
          <p className="text-xs text-[var(--color-text-secondary)] p-4 text-center">
            Aucun run disponible.
          </p>
        ) : (
          items.map((item) => {
            const isSelected = selected.includes(item.runId)
            return (
              <button
                key={item.runId}
                data-testid={`multirun-item-${item.runId}`}
                onClick={() => toggle(item.runId)}
                className={`w-full text-left rounded-md p-3 transition-colors flex items-center gap-3 ${
                  isSelected
                    ? 'bg-[var(--color-accent)]/10 ring-1 ring-[var(--color-accent)]'
                    : 'hover:bg-[var(--color-bg-hover)]'
                }`}
              >
                <span
                  className={`flex-shrink-0 w-4 h-4 rounded border ${
                    isSelected
                      ? 'bg-[var(--color-accent)] border-[var(--color-accent)]'
                      : 'border-[var(--color-border)]'
                  }`}
                  aria-hidden="true"
                />
                <span className="flex flex-col gap-0.5 min-w-0">
                  <span className="text-xs font-medium text-[var(--color-text-primary)] truncate">
                    {item.campaignName ?? '—'}
                  </span>
                  <span className="text-[10px] text-[var(--color-text-secondary)]">
                    {wafLabel(item.adapterType)}{item.executionPath ? ` · ${item.executionPath}` : ''} · {formatDate(item.completedAt)}
                  </span>
                </span>
              </button>
            )
          })
        )}
      </div>
    </div>
  )
}
