// src/frontend/src/routes/Campaigns.tsx — Campagnes (T-07-D, F69)
// UC couverts : UC-CAMP-001 à UC-CAMP-006
// États run : PENDING, ADAPTER_READY, RUNNING, COMPLETED, FAILED, INTERRUPTED, CANCELLED
// D-32 : seuls les scénarios validés sont acceptés dans un corpus — erreur explicite sinon.
// D-36 : ADAPTER_READY → commande CLI affichée (correcte via nginx HTTPS), 0 bouton de bascule.
// F69 : multi-runs, comparaison D-46, filtre statut, annulation, RunSnapshot, orchestrateur.

import { useState, useEffect, useCallback, useRef } from 'react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Terminal, Plus, X, AlertCircle, ChevronDown, ChevronRight, Copy, Check } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { usePolling } from '@/hooks/usePolling'
import {
  simulatedCampaigns,
  simulatedScenarios,
  simulatedAdapters,
  simulatedOrchestratorStatus,
  simulatedExperiment,
} from '@/fixtures/index'
import { apiFetch, IS_SIMULATED } from '@/lib/dataProvider'
import { getOrCreateSessionId } from '@/lib/session'
import { formatCompleteness } from '@/lib/formatCompleteness'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { PollingIndicator } from '@/components/app/PollingIndicator'

// ── Types ──────────────────────────────────────────────────────────────────────

type RunStatus =
  | 'PENDING'
  | 'ADAPTER_READY'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'INTERRUPTED'
  | 'CANCELLED'

interface Run {
  id: string
  campaignId?: string
  adapterType?: string
  executionPath?: string | null
  executionId?: string
  status: RunStatus
  heartbeatAt?: string | null
  reservedAt?: string | null
  completedAt?: string | null
  createdAt?: string
  runSnapshotId?: string | null
  experimentId?: string | null
  experimentOrder?: number | null
  targetMode?: string | null
  metrics?: {
    recall_det: number | null
    fpr_det: number | null
    na_reason: string | null
  }
  data_completeness?: string
  dataCompleteness?: string
}

interface Campaign {
  id: string
  name: string
  description?: string
  status: string
  createdAt?: string
  updatedAt?: string
}

interface CampaignListResponse {
  items: Campaign[]
  total: number
}

interface ScenarioListResponse {
  items: Array<{
    id: string
    name: string
    classification: string
    validated: boolean
    description?: string
  }>
  total: number
}

interface AdapterListResponse {
  items: Array<{ id: string; name: string; version?: string; adapterType: string }>
  total: number
}

interface RunSpec {
  adapterType: string | null
  executionPath: string
  targetMode: string
}

interface RunSnapshot {
  id: string
  runId: string
  adapterType: string
  adapterVersion?: string | null
  crsVersion?: string | null
  wafImageDigest?: string | null
  targetImageDigest?: string | null
  scenarioCorpusHash?: string | null
  runtimeProfile?: string | null
  configData?: string | null
  targetMode?: string | null
  createdAt: string
}

// ── Normalisation run API (snake_case ou camelCase) ───────────────────────────

function normalizeRun(r: Record<string, unknown>): Run {
  return {
    id: r.id as string,
    campaignId: (r.campaign_id ?? r.campaignId) as string | undefined,
    adapterType: (r.adapter_type ?? r.adapterType ?? r.adapter) as string | undefined,
    executionPath: (r.execution_path ?? r.executionPath) as string | null | undefined,
    executionId: (r.execution_id ?? r.executionId) as string | undefined,
    status: r.status as RunStatus,
    heartbeatAt: (r.heartbeat_at ?? r.heartbeatAt) as string | null | undefined,
    reservedAt: (r.reserved_at ?? r.reservedAt) as string | null | undefined,
    completedAt: (r.completed_at ?? r.completedAt) as string | null | undefined,
    createdAt: (r.created_at ?? r.createdAt) as string | undefined,
    runSnapshotId: (r.run_snapshot_id ?? r.runSnapshotId) as string | null | undefined,
    experimentId: (r.experiment_id ?? r.experimentId) as string | null | undefined,
    experimentOrder: (r.experiment_order ?? r.experimentOrder) as number | null | undefined,
    targetMode: (r.target_mode ?? r.targetMode) as string | null | undefined,
    data_completeness: (r.data_completeness) as string | undefined,
    dataCompleteness: (r.dataCompleteness ?? r.data_completeness) as string | undefined,
  }
}

// ── Constantes ─────────────────────────────────────────────────────────────────

const CLASSIFICATION_LABELS: Record<string, string> = {
  malicious: 'Malveillants',
  benign: 'Bénins',
  ambiguous: 'Ambigus',
  unknown: 'Inconnus',
}
const CLASSIFICATION_ORDER = ['malicious', 'benign', 'ambiguous', 'unknown']
const CLASSIFICATION_COLORS: Record<string, string> = {
  malicious: 'text-red-400',
  benign: 'text-green-400',
  ambiguous: 'text-yellow-400',
  unknown: 'text-gray-400',
}

const ACTIVE_STATUSES = new Set<RunStatus>(['PENDING', 'ADAPTER_READY', 'RUNNING'])
const TERMINAL_STATUSES = new Set<RunStatus>(['COMPLETED', 'FAILED', 'CANCELLED', 'INTERRUPTED'])

// Adaptateurs valides par chemin (B1 : validation UI côté client)
const ADAPTERS_FOR_PATH: Record<string, Set<string>> = {
  A: new Set(['modsecurity-crs', 'coraza-crs']),
  B: new Set(['no-waf', 'generic-http']),
  C: new Set(),  // aucun adaptateur pour le chemin C
}

// Scénarios pré-sélectionnés par type de campagne (C3)
const PEDAGOGICAL_SCENARIO_COUNT = 5  // 5 premiers validés
const TECHNICAL_SCENARIO_COUNT = 15   // tous les validés

// LocalStorage key pour la persistance (H)
const LS_LAST_CAMPAIGN = 'waf_playground_last_campaign_id'

// ── Helpers libellés ───────────────────────────────────────────────────────────

function wafLabel(adapterType?: string | null): string {
  if (!adapterType || adapterType === 'none') return '—'
  if (adapterType === 'coraza-crs') return 'Coraza + CRS'
  if (adapterType === 'modsecurity-crs') return 'ModSecurity + CRS'
  if (adapterType === 'no-waf') return 'Aucun WAF'
  if (adapterType === 'generic-http') return 'HTTP générique'
  return adapterType
}

function pathLabel(path?: string | null): string {
  if (path === 'A') return 'A · WAF actif'
  if (path === 'B') return 'B · WAF transparent'
  if (path === 'C') return 'C · Baseline directe'
  return path ?? '—'
}

const TARGET_MODE_STYLES: Record<string, string> = {
  simulate: 'border-blue-700/60 text-blue-400',
  observe: 'border-gray-700/60 text-gray-400',
  secure: 'border-green-700/60 text-green-400',
}

function targetModeLabel(mode?: string | null): string {
  if (mode === 'simulate') return 'simulate'
  if (mode === 'observe') return 'observe'
  if (mode === 'secure') return 'secure'
  return mode ?? '—'
}


// ── CopyButton ──────────────────────────────────────────────────────────────────

function CopyButton({ text, label = 'Copier' }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false)
  function handleCopy() {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }
  return (
    <button
      type="button"
      onClick={handleCopy}
      className="inline-flex items-center gap-1 text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-accent)]"
      title={label}
    >
      {copied ? <Check size={11} className="text-green-400" /> : <Copy size={11} />}
      {copied ? 'Copié !' : label}
    </button>
  )
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function Campaigns() {
  const { t } = useTranslation(['ui', 'domains', 'errors'])
  const sessionId = getOrCreateSessionId()

  // ── Form state ────────────────────────────────────────────────────────────
  const [createError, setCreateError] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [step, setStep] = useState<1 | 2>(1)
  const [checkedScenarios, setCheckedScenarios] = useState<Set<string>>(new Set())
  const [registeredAdapter, setRegisteredAdapter] = useState<{ id: string; name: string; version?: string; adapterType: string } | null>(null)

  // Form step 1 : configuration
  const [campaignType, setCampaignType] = useState<'technical' | 'pedagogical'>('pedagogical')
  const [isComparative, setIsComparative] = useState(false)
  const [runSpecs, setRunSpecs] = useState<RunSpec[]>([
    { adapterType: null, executionPath: 'A', targetMode: 'simulate' },
  ])

  // ── Filter + pagination state ─────────────────────────────────────────────
  const [filterStatus, setFilterStatus] = useState<string>('')
  const [searchText, setSearchText] = useState('')
  const [page, setPage] = useState(0)
  const PAGE_SIZE = 20

  // ── Runs par campagne ─────────────────────────────────────────────────────
  const [runsPerCampaign, setRunsPerCampaign] = useState<Record<string, Run[]>>({})

  // ── Annulation en cours ───────────────────────────────────────────────────
  const [cancellingId, setCancellingId] = useState<string | null>(null)

  // ── Snapshots par run ─────────────────────────────────────────────────────
  const [snapshots, setSnapshots] = useState<Record<string, RunSnapshot | null>>({})
  const [expandedSnapshots, setExpandedSnapshots] = useState<Set<string>>(new Set())

  // ── Campagnes : polling adaptatif ─────────────────────────────────────────
  const [campaignsData, setCampaignsData] = useState<CampaignListResponse | null>(
    IS_SIMULATED
      ? { items: simulatedCampaigns.items as unknown as Campaign[], total: simulatedCampaigns.items.length }
      : null,
  )
  const [campaignsLoading, setCampaignsLoading] = useState(!IS_SIMULATED)
  const [campaignsError, setCampaignsError] = useState<string | null>(null)
  const hasCampaignsDataRef = useRef(IS_SIMULATED)

  const handleCampaignsData = useCallback(
    (data: CampaignListResponse) => {
      setCampaignsLoading(false)
      hasCampaignsDataRef.current = true
      setCampaignsData(data)
      // Pré-remplir les runs depuis les données embarquées (liste API ou mocks)
      const embeddedRuns: Record<string, Run[]> = {}
      data.items.forEach((c) => {
        const raw = (c as unknown as { runs?: unknown[] }).runs
        if (Array.isArray(raw) && raw.length > 0) {
          embeddedRuns[c.id] = raw.map((r) => normalizeRun(r as Record<string, unknown>))
        }
      })
      if (Object.keys(embeddedRuns).length > 0) {
        setRunsPerCampaign((prev) => ({ ...prev, ...embeddedRuns }))
      }
      // Fetch séparé pour les campagnes de la session courante (overrides si disponible)
      data.items
        .filter((c) => c.description === sessionId)
        .forEach((c) => {
          apiFetch<{ items: Run[] }>(`/api/campaigns/${c.id}/runs?limit=50`)
            .then((d) => setRunsPerCampaign((prev) => ({ ...prev, [c.id]: d.items })))
            .catch(() => {})
        })
    },
    [sessionId],
  )

  const handleCampaignsError = useCallback((err: Error) => {
    setCampaignsLoading(false)
    if (!hasCampaignsDataRef.current) setCampaignsError(err.message)
  }, [])

  const allCampaigns = campaignsData?.items ?? []
  const sessionCampaigns = allCampaigns.filter((c) => c.description === sessionId)

  const hasActiveRuns = allCampaigns.some((c) =>
    runsPerCampaign[c.id]?.some((r) => ACTIVE_STATUSES.has(r.status)),
  )

  const { pollingStatus, backoffDelay, lastRefresh } = usePolling<CampaignListResponse>({
    url: '/api/campaigns?limit=200',
    isRunning: hasActiveRuns,
    enabled: !IS_SIMULATED,
    onData: handleCampaignsData,
    onError: handleCampaignsError,
  })

  // En mode simulated : initialise les runs + expérience demo
  useEffect(() => {
    if (!IS_SIMULATED) return
    const sim: Record<string, Run[]> = {}
    simulatedCampaigns.items.forEach((c) => {
      sim[c.id] = (c.runs as unknown as Run[]) ?? []
    })
    // Inject les runs de l'expérience demo dans camp-demo-01
    sim['camp-demo-01'] = simulatedExperiment.runs as unknown as Run[]
    setRunsPerCampaign(sim)
  }, [])

  // ── Orchestrateur ─────────────────────────────────────────────────────────
  const orchestratorState = useData<{ mode: string }>(
    '/api/orchestrator/status',
    simulatedOrchestratorStatus,
  )
  const orchestratorMode = orchestratorState.status === 'ok'
    ? orchestratorState.data.mode
    : 'manual'

  // ── Scénarios + adaptateurs ───────────────────────────────────────────────
  const scenariosState = useData<ScenarioListResponse>(
    '/api/scenarios',
    {
      items: simulatedScenarios.items as unknown as ScenarioListResponse['items'],
      total: simulatedScenarios.items.length,
    },
  )

  const adaptersState = useData<AdapterListResponse>(
    '/api/adapters',
    {
      items: [
        { id: simulatedAdapters.active.id, name: simulatedAdapters.active.name, version: simulatedAdapters.active.version, adapterType: 'modsecurity-crs' },
      ],
      total: 1,
    },
  )

  const validatedScenarios = scenariosState.status === 'ok'
    ? scenariosState.data.items.filter((s) => s.validated)
    : []
  const adapters = registeredAdapter
    ? [registeredAdapter]
    : adaptersState.status === 'ok' ? adaptersState.data.items : []

  // ── Pré-sélection scénarios selon type de campagne (C3) ───────────────────
  useEffect(() => {
    if (!showForm || validatedScenarios.length === 0) return
    const count = campaignType === 'pedagogical' ? PEDAGOGICAL_SCENARIO_COUNT : TECHNICAL_SCENARIO_COUNT
    setCheckedScenarios(new Set(validatedScenarios.slice(0, count).map((s) => s.id)))
  }, [showForm, campaignType, validatedScenarios.length])

  // ── Synchronisation adapterType null → premier adapter valide (F92) ────────
  // Quand les adaptateurs arrivent (ou qu'un adapter est enregistré),
  // remplir tout adapterType null avec le premier adapter valide pour ce chemin.
  // Ne touche jamais un adapterType non-null (choix explicite de l'utilisateur préservé).
  useEffect(() => {
    const available = registeredAdapter
      ? [registeredAdapter]
      : adaptersState.status === 'ok' ? adaptersState.data.items : []
    if (available.length === 0) return
    setRunSpecs((prev) => {
      const hasNull = prev.some(
        (spec) => spec.executionPath !== 'C' && spec.adapterType === null
      )
      if (!hasNull) return prev  // rien à faire, évite le re-render inutile
      return prev.map((spec) => {
        if (spec.executionPath === 'C' || spec.adapterType !== null) return spec
        const valid = available.filter(
          (a) => ADAPTERS_FOR_PATH[spec.executionPath]?.has(a.adapterType)
        )
        return valid.length > 0 ? { ...spec, adapterType: valid[0].adapterType } : spec
      })
    })
  }, [adaptersState, registeredAdapter])

  // ── Corpus groupé par classification ──────────────────────────────────────
  const groupedScenarios = CLASSIFICATION_ORDER
    .map((cls) => ({
      cls,
      label: CLASSIFICATION_LABELS[cls] ?? cls,
      scenarios: validatedScenarios.filter((s) => s.classification === cls),
    }))
    .filter((g) => g.scenarios.length > 0)

  // ── Gestion RunSpec (multi-runs) ──────────────────────────────────────────

  function getDefaultAdapterForPath(path: string, existing: string | null): string | null {
    if (path === 'A') {
      if (existing && ADAPTERS_FOR_PATH.A.has(existing)) return existing
      return adapters.find((a) => ADAPTERS_FOR_PATH.A.has(a.adapterType))?.adapterType ?? 'modsecurity-crs'
    }
    if (path === 'B') {
      if (existing && ADAPTERS_FOR_PATH.B.has(existing)) return existing
      return 'no-waf'
    }
    return null  // path C
  }

  function updateRunSpec(index: number, patch: Partial<RunSpec>) {
    setRunSpecs((prev) => {
      const next = [...prev]
      const updated = { ...next[index], ...patch }
      // Auto-correction adaptateur si chemin change
      if (patch.executionPath !== undefined) {
        updated.adapterType = getDefaultAdapterForPath(patch.executionPath, updated.adapterType)
      }
      next[index] = updated
      return next
    })
  }

  function addRunSpec() {
    setRunSpecs((prev) => [...prev, { adapterType: getDefaultAdapterForPath('A', null), executionPath: 'A', targetMode: 'simulate' }])
  }

  function removeRunSpec(index: number) {
    setRunSpecs((prev) => prev.filter((_, i) => i !== index))
  }

  // ── Présets cas d'usage (C2) ──────────────────────────────────────────────

  function applyPreset(preset: 'engines' | 'paths') {
    if (preset === 'engines') {
      setRunSpecs([
        { adapterType: 'modsecurity-crs', executionPath: 'A', targetMode: 'simulate' },
        { adapterType: 'coraza-crs', executionPath: 'A', targetMode: 'simulate' },
        { adapterType: null, executionPath: 'C', targetMode: 'simulate' },
      ])
    } else {
      setRunSpecs([
        { adapterType: 'modsecurity-crs', executionPath: 'A', targetMode: 'simulate' },
        { adapterType: 'no-waf', executionPath: 'B', targetMode: 'simulate' },
        { adapterType: null, executionPath: 'C', targetMode: 'simulate' },
      ])
    }
    setIsComparative(true)
  }

  // ── Création campagne ─────────────────────────────────────────────────────

  async function handleCreateCampaign(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setCreateError(null)

    const form = e.currentTarget
    const data = new FormData(form)
    const name = data.get('name') as string

    // Validation step 1 → step 2
    if (step === 1) {
      // Validation des RunSpecs (B2 côté client)
      for (let i = 0; i < runSpecs.length; i++) {
        const spec = runSpecs[i]
        if (spec.executionPath === 'A' && !ADAPTERS_FOR_PATH.A.has(spec.adapterType ?? '')) {
          setCreateError(`Run ${i + 1} : chemin A requiert ModSecurity ou Coraza.`)
          return
        }
        if (spec.executionPath === 'B' && !ADAPTERS_FOR_PATH.B.has(spec.adapterType ?? '')) {
          setCreateError(`Run ${i + 1} : chemin B requiert no-waf ou generic-http.`)
          return
        }
        if (spec.executionPath === 'C' && spec.adapterType !== null) {
          setCreateError(`Run ${i + 1} : chemin C (baseline) ne doit pas avoir d'adaptateur.`)
          return
        }
      }
      setStep(2)
      return
    }

    // Validation step 2 : scénarios
    const scenarioIds = Array.from(checkedScenarios)
    if (scenariosState.status === 'ok') {
      const allValidated = scenarioIds.every((id) =>
        scenariosState.data.items.find((s) => s.id === id)?.validated,
      )
      if (!allValidated) {
        setCreateError(t('errors:scenario_not_validated'))
        return
      }
    }
    if (scenarioIds.length === 0) {
      setCreateError('Sélectionner au moins 1 scénario.')
      return
    }

    try {
      // 1. Créer la campagne
      const campaign = await apiFetch<{ id: string }>('/api/campaigns/v2', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, description: sessionId, scenarioIds, type: campaignType }),
      })

      // 2. Créer l'expérience (runs multiples si comparatif)
      const runs = runSpecs.map((spec) => ({
        adapterType: spec.adapterType,
        executionPath: spec.executionPath,
        targetMode: spec.targetMode,
      }))

      const experiment = await apiFetch<{ id: string }>('/api/experiments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, campaignId: campaign.id, runs }),
      })

      // 3. Démarrer l'expérience
      await apiFetch(`/api/experiments/${experiment.id}/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      })

      // Ajout optimiste
      const newCampaign: Campaign = {
        id: campaign.id,
        name,
        description: sessionId,
        status: 'RUNNING',
        createdAt: new Date().toISOString(),
      }
      setCampaignsData((prev) =>
        prev
          ? { ...prev, items: [newCampaign, ...prev.items], total: prev.total + 1 }
          : { items: [newCampaign], total: 1 },
      )
      apiFetch<{ items: Run[] }>(`/api/campaigns/${campaign.id}/runs?limit=50`)
        .then((d) => setRunsPerCampaign((prev) => ({ ...prev, [campaign.id]: d.items })))
        .catch(() => {})

      // Persistance localStorage (H)
      localStorage.setItem(LS_LAST_CAMPAIGN, campaign.id)
      setShowForm(false)
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : t('errors:unknown'))
    }
  }

  // ── Annulation campagne (E) ───────────────────────────────────────────────

  async function handleCancel(campaignId: string) {
    setCancellingId(campaignId)
    try {
      // Trouver l'experiment_id via les runs
      const campaignRuns = runsPerCampaign[campaignId] ?? []
      const expId = campaignRuns.find((r) => r.experimentId)?.experimentId
      if (expId) {
        await apiFetch(`/api/experiments/${expId}/cancel`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
        })
      } else {
        await apiFetch(`/api/campaigns/${campaignId}/cancel`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
        })
      }
      // Rafraîchit les runs après annulation
      const d = await apiFetch<{ items: Run[] }>(`/api/campaigns/${campaignId}/runs?limit=50`)
      setRunsPerCampaign((prev) => ({ ...prev, [campaignId]: d.items }))
    } catch {
      // Silencieux : le polling corrigera l'état
    } finally {
      setCancellingId(null)
    }
  }

  // ── RunSnapshot (F) ───────────────────────────────────────────────────────

  async function loadSnapshot(runId: string) {
    if (snapshots[runId] !== undefined) return
    try {
      const snap = await apiFetch<RunSnapshot>(`/api/runs/${runId}/snapshot`)
      setSnapshots((prev) => ({ ...prev, [runId]: snap }))
    } catch {
      setSnapshots((prev) => ({ ...prev, [runId]: null }))
    }
  }

  function toggleSnapshot(runId: string) {
    const next = new Set(expandedSnapshots)
    if (next.has(runId)) {
      next.delete(runId)
    } else {
      next.add(runId)
      loadSnapshot(runId)
    }
    setExpandedSnapshots(next)
  }

  // ── Filtres + pagination (G2) ─────────────────────────────────────────────

  const filteredCampaigns = allCampaigns.filter((c) => {
    if (filterStatus && c.status !== filterStatus) return false
    if (searchText && !c.name.toLowerCase().includes(searchText.toLowerCase())) return false
    return true
  })
  const totalFiltered = filteredCampaigns.length
  const paginatedCampaigns = filteredCampaigns.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)
  const totalPages = Math.ceil(totalFiltered / PAGE_SIZE)

  // Reset page si filtre change
  useEffect(() => { setPage(0) }, [filterStatus, searchText])

  // ── Restauration localStorage (H) ─────────────────────────────────────────
  // (simple : on highlight la dernière campagne créée — pas d'URL param ici)

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title={t('campaigns.title', { ns: 'ui' })}
        subtitle={t('campaigns.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Lance et suit les exécutions de test WAF.',
        })}
        action={
          <div className="flex items-center gap-4">
            {!IS_SIMULATED && (
              <PollingIndicator
                pollingStatus={pollingStatus}
                backoffDelay={backoffDelay}
                lastRefresh={lastRefresh}
              />
            )}
            <button
              className="flex items-center gap-1.5 rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
              onClick={() => { setStep(1); setShowForm((v) => !v); setCreateError(null) }}
              data-testid="toggle-create-form"
            >
              {showForm ? <X size={13} aria-hidden="true" /> : <Plus size={13} aria-hidden="true" />}
              {t('campaigns.new_campaign', { ns: 'ui' })}
            </button>
          </div>
        }
      />

      <div className="p-6 space-y-5">
        {/* ── Indicateur orchestrateur ─────────────────────────────────────── */}
        <OrchestratorIndicator mode={orchestratorMode} />

        {/* ── Formulaire de création ───────────────────────────────────────── */}
        {showForm && (
          <Panel title={t('campaigns.new_campaign', { ns: 'ui' })}>
            <form onSubmit={handleCreateCampaign} className="space-y-4" data-testid="create-campaign-form">
              <h3 aria-live="polite" className="font-semibold">
                {step === 1 ? 'Étape 1 sur 2 · Configuration' : 'Étape 2 sur 2 · Scénarios validés'}
              </h3>

              {/* ── Step 1 : configuration ─────────────────────────────────── */}
              <section hidden={step !== 1} className="space-y-5">
                <p className="text-xs text-[var(--color-text-secondary)]">
                  <span className="text-red-400">*</span> Champs obligatoires
                </p>

                {/* Nom */}
                <div>
                  <label className="block text-xs font-medium text-[var(--color-text-secondary)] mb-1" htmlFor="camp-name">
                    Nom <span className="text-red-400" aria-hidden="true">*</span>
                  </label>
                  <input
                    id="camp-name"
                    name="name"
                    type="text"
                    required
                    className="w-full max-w-sm rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-accent)] focus:outline-none"
                    data-testid="field-campaign-name"
                  />
                </div>

                {/* Type de campagne (C3) */}
                <div>
                  <label className="block text-xs font-medium text-[var(--color-text-secondary)] mb-1">
                    Type de campagne
                  </label>
                  <div className="flex gap-3">
                    {[
                      { value: 'pedagogical' as const, label: 'Pédagogique', desc: '5 scénarios représentatifs' },
                      { value: 'technical' as const, label: 'Qualification', desc: 'Corpus complet (15 scénarios)' },
                    ].map(({ value, label, desc }) => (
                      <label key={value} className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="radio"
                          name="campaignType"
                          value={value}
                          checked={campaignType === value}
                          onChange={() => setCampaignType(value)}
                          className="accent-[var(--color-accent)]"
                          data-testid={`campaign-type-${value}`}
                        />
                        <span>
                          <span className="text-sm font-medium text-[var(--color-text-primary)]">{label}</span>
                          <span className="ml-1 text-xs text-[var(--color-text-secondary)]">{desc}</span>
                        </span>
                      </label>
                    ))}
                  </div>
                </div>

                {/* Toggle comparatif + présets (C1/C2) */}
                <div className="space-y-3">
                  <div className="flex items-center gap-3">
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={isComparative}
                        onChange={(e) => {
                          setIsComparative(e.target.checked)
                          if (!e.target.checked) {
                            setRunSpecs([{ adapterType: runSpecs[0]?.adapterType ?? 'modsecurity-crs', executionPath: runSpecs[0]?.executionPath ?? 'A', targetMode: runSpecs[0]?.targetMode ?? 'simulate' }])
                          }
                        }}
                        className="accent-[var(--color-accent)]"
                        data-testid="toggle-comparative"
                      />
                      <span className="text-sm font-medium text-[var(--color-text-primary)]">Expérience comparative</span>
                    </label>
                    {isComparative && (
                      <div className="flex gap-2 ml-2">
                        <button
                          type="button"
                          onClick={() => applyPreset('engines')}
                          className="rounded border border-[var(--color-border)] px-2 py-0.5 text-xs hover:bg-[var(--color-bg-elevated)]"
                          data-testid="preset-engines"
                        >
                          Comparer moteurs
                        </button>
                        <button
                          type="button"
                          onClick={() => applyPreset('paths')}
                          className="rounded border border-[var(--color-border)] px-2 py-0.5 text-xs hover:bg-[var(--color-bg-elevated)]"
                          data-testid="preset-paths"
                        >
                          Comparer chemins
                        </button>
                      </div>
                    )}
                  </div>

                  {/* Configurations de runs (B2 : désactivation dynamique) */}
                  <div className="space-y-3" data-testid="run-specs">
                    {runSpecs.map((spec, i) => (
                      <RunSpecRow
                        key={i}
                        index={i}
                        spec={spec}
                        adapters={adapters}
                        canRemove={runSpecs.length > 1}
                        onUpdate={(patch) => updateRunSpec(i, patch)}
                        onRemove={() => removeRunSpec(i)}
                        onRegisterAdapter={setRegisteredAdapter}
                      />
                    ))}
                    {isComparative && runSpecs.length < 4 && (
                      <button
                        type="button"
                        onClick={addRunSpec}
                        className="text-xs text-[var(--color-accent)] hover:underline"
                        data-testid="add-run-spec"
                      >
                        + Ajouter un run
                      </button>
                    )}
                  </div>
                </div>
              </section>

              {/* ── Step 2 : scénarios ────────────────────────────────────── */}
              <section hidden={step !== 2} className="space-y-3">
                <p className="text-sm text-[var(--color-text-secondary)]">
                  {runSpecs.length} run(s) · {campaignType === 'pedagogical' ? 'Pédagogique' : 'Qualification'}
                </p>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-xs font-medium text-[var(--color-text-secondary)]">
                    {checkedScenarios.size} sur {validatedScenarios.length} sélectionnés
                  </label>
                  {validatedScenarios.length > 0 && (
                    <div className="flex gap-3">
                      <button
                        type="button"
                        className="text-xs text-[var(--color-accent)] hover:underline"
                        onClick={() => setCheckedScenarios(new Set(validatedScenarios.map((s) => s.id)))}
                        data-testid="select-all-scenarios"
                      >
                        Tout sélectionner
                      </button>
                      <button
                        type="button"
                        className="text-xs text-[var(--color-text-secondary)] hover:underline"
                        onClick={() => setCheckedScenarios(new Set())}
                        data-testid="deselect-all-scenarios"
                      >
                        Tout désélectionner
                      </button>
                    </div>
                  )}
                </div>

                {validatedScenarios.length === 0 ? (
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('common.empty_state', { ns: 'ui' })}
                  </p>
                ) : (
                  <div className="space-y-3" data-testid="scenario-checkboxes">
                    {groupedScenarios.map(({ cls, label, scenarios }) => (
                      <div key={cls}>
                        <p className={`text-xs font-semibold mb-1.5 ${CLASSIFICATION_COLORS[cls] ?? 'text-gray-400'}`}>
                          {label} ({scenarios.length})
                        </p>
                        <ul className="space-y-1.5 pl-1">
                          {scenarios.map((s) => (
                            <li key={s.id} className="flex items-start gap-2">
                              <input
                                type="checkbox"
                                id={`scen-${s.id}`}
                                checked={checkedScenarios.has(s.id)}
                                onChange={(e) => {
                                  const next = new Set(checkedScenarios)
                                  if (e.target.checked) next.add(s.id)
                                  else next.delete(s.id)
                                  setCheckedScenarios(next)
                                }}
                                className="accent-[var(--color-accent)] mt-0.5 shrink-0"
                                data-testid={`scenario-checkbox-${s.id}`}
                              />
                              <label htmlFor={`scen-${s.id}`} className="text-sm text-[var(--color-text-primary)] cursor-pointer leading-snug">
                                <span className="font-mono text-xs text-[var(--color-text-secondary)]">{s.id}</span>
                                {s.description && (
                                  <span className="ml-1 text-xs text-[var(--color-text-secondary)]">— {s.description}</span>
                                )}
                              </label>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Erreur */}
              {createError && (
                <p role="alert" className="text-xs text-[var(--color-sev-critical)]" data-testid="create-error">
                  {createError}
                </p>
              )}

              <div className="flex gap-2">
                {step === 2 && (
                  <button type="button" className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs" onClick={() => { setStep(1); setCreateError(null) }}>
                    Retour
                  </button>
                )}
                <button
                  type="submit"
                  className="rounded-md bg-[var(--color-action)] px-3 py-1.5 text-xs font-medium text-white disabled:opacity-40 disabled:cursor-not-allowed"
                  data-testid={step === 1 ? 'next-campaign-step' : 'submit-create-campaign'}
                  disabled={adapters.length === 0 && runSpecs.some((s) => s.executionPath !== 'C')}
                >
                  {step === 1 ? 'Suivant →' : 'Créer et démarrer'}
                </button>
                <button
                  type="button"
                  className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]"
                  onClick={() => { setShowForm(false); setCreateError(null) }}
                >
                  {t('common.cancel', { ns: 'ui' })}
                </button>
              </div>
            </form>
          </Panel>
        )}

        {/* ── Filtres + recherche (G2) ─────────────────────────────────────── */}
        {!campaignsLoading && sessionCampaigns.length > 0 && (
          <div className="flex flex-wrap items-center gap-3" data-testid="campaigns-filters">
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
              data-testid="filter-status"
            >
              <option value="">Tous les statuts</option>
              <option value="RUNNING">En cours</option>
              <option value="COMPLETED">Terminées</option>
              <option value="CANCELLED">Annulées</option>
              <option value="INTERRUPTED">Interrompues</option>
              <option value="FAILED">Échouées</option>
              <option value="PENDING">En attente</option>
            </select>
            <input
              type="search"
              placeholder="Rechercher par nom…"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)] w-40"
              data-testid="search-campaigns"
            />
            <span className="text-xs text-[var(--color-text-secondary)]">
              {totalFiltered} résultat{totalFiltered !== 1 ? 's' : ''}
            </span>
          </div>
        )}

        {/* ── Liste des campagnes ───────────────────────────────────────── */}
        {campaignsLoading ? (
          <div className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" />
        ) : campaignsError !== null ? (
          <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]">
            {campaignsError}
          </div>
        ) : filteredCampaigns.length === 0 ? (
          <Panel>
            <p className="text-sm text-[var(--color-text-secondary)]" data-testid="empty-campaigns">
              {sessionCampaigns.length === 0
                ? 'Aucune campagne dans cette session. Créez votre première campagne ci-dessus.'
                : 'Aucune campagne ne correspond aux filtres sélectionnés.'}
            </p>
          </Panel>
        ) : (
          <>
            <div className="space-y-4" data-testid="campaign-list">
              {paginatedCampaigns.map((campaign) => {
                const runs = runsPerCampaign[campaign.id] ?? []
                const hasActive = runs.some((r) => ACTIVE_STATUSES.has(r.status))
                const hasTerminal = runs.some((r) => TERMINAL_STATUSES.has(r.status))
                const experimentGroups = groupByExperiment(runs)
                const isCancelling = cancellingId === campaign.id

                return (
                  <div
                    key={campaign.id}
                    className="rounded-lg border border-[var(--color-border)] bg-panel-surface"
                    data-testid={`campaign-${campaign.id}`}
                  >
                    {/* En-tête campagne */}
                    <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--color-border)]">
                      <div className="flex items-center gap-3 min-w-0">
                        <span className="font-semibold text-sm text-[var(--color-text-primary)] truncate">{campaign.name}</span>
                        <RunStatusBadge status={campaign.status as RunStatus} />
                        {campaign.createdAt && !isNaN(new Date(campaign.createdAt).getTime()) && (
                          <span className="text-xs text-[var(--color-text-secondary)] whitespace-nowrap">
                            {new Date(campaign.createdAt).toLocaleString()}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {/* Annulation (E) */}
                        {hasActive && !IS_SIMULATED && (
                          <button
                            type="button"
                            onClick={() => handleCancel(campaign.id)}
                            disabled={isCancelling}
                            className="rounded border border-red-700/60 px-2 py-0.5 text-xs text-red-400 hover:bg-red-950/30 disabled:opacity-40"
                            data-testid={`cancel-campaign-${campaign.id}`}
                          >
                            {isCancelling ? '…' : 'Annuler'}
                          </button>
                        )}
                        {/* Lien comparaison si ≥ 2 runs terminaux */}
                        {hasTerminal && runs.filter((r) => TERMINAL_STATUSES.has(r.status)).length >= 2 && (
                          <Link
                            to={`/benchmark?experiment=${runs.find((r) => r.experimentId)?.experimentId ?? ''}`}
                            className="text-xs font-medium text-[var(--color-accent)] hover:underline whitespace-nowrap"
                            data-testid={`compare-link-${campaign.id}`}
                          >
                            Comparer les résultats →
                          </Link>
                        )}
                      </div>
                    </div>

                    {/* Runs groupés par expérience */}
                    {runs.length === 0 ? (
                      <div className="px-4 py-3 text-xs text-[var(--color-text-secondary)]">Chargement des runs…</div>
                    ) : (
                      <div className="divide-y divide-[var(--color-border)]">
                        {experimentGroups.map((group, gi) => (
                          <div key={gi} className="px-4 py-2">
                            {experimentGroups.length > 1 && (
                              <p className="text-xs font-semibold text-[var(--color-text-secondary)] mb-1">
                                Expérience {gi + 1} · {group.length} run(s)
                              </p>
                            )}
                            <div className="space-y-2">
                              {group.map((run, ri) => (
                                <RunRow
                                  key={run.id}
                                  run={run}
                                  runIndex={ri}
                                  totalRuns={group.length}
                                  campaignId={campaign.id}
                                  orchestratorMode={orchestratorMode}
                                  snapshot={snapshots[run.id]}
                                  snapshotExpanded={expandedSnapshots.has(run.id)}
                                  onToggleSnapshot={() => toggleSnapshot(run.id)}
                                  t={t as (key: string, opts?: object) => string}
                                />
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>

            {/* Pagination (G2) */}
            {totalPages > 1 && (
              <div className="flex items-center gap-3 justify-center" data-testid="pagination">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((p) => p - 1)}
                  className="rounded border border-[var(--color-border)] px-3 py-1 text-xs disabled:opacity-40"
                  data-testid="page-prev"
                >
                  Précédent
                </button>
                <span className="text-xs text-[var(--color-text-secondary)]">
                  Page {page + 1} / {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page >= totalPages - 1}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded border border-[var(--color-border)] px-3 py-1 text-xs disabled:opacity-40"
                  data-testid="page-next"
                >
                  Suivant
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </main>
  )
}

// ── Helpers ────────────────────────────────────────────────────────────────────

function groupByExperiment(runs: Run[]): Run[][] {
  const groups: Record<string, Run[]> = {}
  const ungrouped: Run[] = []
  for (const run of runs) {
    if (run.experimentId) {
      if (!groups[run.experimentId]) groups[run.experimentId] = []
      groups[run.experimentId].push(run)
    } else {
      ungrouped.push(run)
    }
  }
  // Tri intra-groupe par experiment_order
  Object.values(groups).forEach((g) =>
    g.sort((a, b) => (a.experimentOrder ?? 0) - (b.experimentOrder ?? 0)),
  )
  const expGroups = Object.values(groups)
  if (ungrouped.length > 0) expGroups.push(ungrouped)
  return expGroups
}

// ── OrchestratorIndicator ──────────────────────────────────────────────────────

function OrchestratorIndicator({ mode }: { mode: string }) {
  if (mode === 'auto') {
    return (
      <div
        className="flex items-center gap-2 text-xs text-green-400"
        data-testid="orchestrator-auto"
      >
        <span className="inline-block w-2 h-2 rounded-full bg-green-400" />
        Orchestration automatique active — les runs démarrent dans les 60 s après création.
      </div>
    )
  }
  return (
    <div
      className="flex items-center gap-2 text-xs text-yellow-400"
      data-testid="orchestrator-manual"
    >
      <span className="inline-block w-2 h-2 rounded-full bg-yellow-400" />
      Lancement manuel requis — utilisez la commande CLI ci-dessous pour démarrer les runs.
    </div>
  )
}

// ── RunRow ─────────────────────────────────────────────────────────────────────

interface RunRowProps {
  run: Run
  runIndex: number
  totalRuns: number
  campaignId: string
  orchestratorMode: string
  snapshot: RunSnapshot | null | undefined
  snapshotExpanded: boolean
  onToggleSnapshot: () => void
  t: (key: string, opts?: object) => string
}

function RunRow({ run, runIndex, totalRuns, campaignId, orchestratorMode, snapshot, snapshotExpanded, onToggleSnapshot, t }: RunRowProps) {
  const isActive = ACTIVE_STATUSES.has(run.status)
  const isTerminal = TERMINAL_STATUSES.has(run.status)
  const hasSnapshot = run.runSnapshotId !== null && run.runSnapshotId !== undefined

  const cliCommand = run.experimentId
    ? `python3 src/cli/main.py experiment start ${run.experimentId}`
    : ''

  return (
    <div className="text-xs" data-testid={`run-${run.id}`}>
      <div className="flex items-center gap-3 flex-wrap">
        {/* Progression run N/total */}
        {totalRuns > 1 && (
          <span className="text-[var(--color-text-secondary)] shrink-0">
            Run {runIndex + 1}/{totalRuns}
          </span>
        )}

        {/* Adaptateur + chemin + mode */}
        <span className="text-[var(--color-text-secondary)] whitespace-nowrap">
          {wafLabel(run.adapterType)}
        </span>
        {run.executionPath && (
          <span className="rounded-full border border-[var(--color-border)] px-2 py-0.5 text-[var(--color-text-secondary)] whitespace-nowrap">
            {pathLabel(run.executionPath)}
          </span>
        )}
        {run.targetMode && (
          <span className={`rounded-full border px-2 py-0.5 whitespace-nowrap ${TARGET_MODE_STYLES[run.targetMode] ?? 'border-gray-700/60 text-gray-400'}`}>
            {targetModeLabel(run.targetMode)}
          </span>
        )}

        {/* Statut */}
        <RunStatusBadge status={run.status} />

        {/* Complétude */}
        {(run.data_completeness || run.dataCompleteness) && (
          <span className="text-[var(--color-text-secondary)]" data-testid={`data-completeness-${run.id}`}>
            {formatCompleteness(
              (run.data_completeness || run.dataCompleteness) as string,
              t as (key: string, opts?: object) => string,
            )}
          </span>
        )}

        {/* Actions */}
        <div className="flex items-center gap-3 ml-auto">
          {isActive && (
            <Link to={`/monitor?campaign=${campaignId}`} className="font-medium text-[var(--color-accent)] hover:underline whitespace-nowrap" data-testid={`live-monitor-link-${campaignId}`}>
              Suivi en direct →
            </Link>
          )}
          {run.status === 'COMPLETED' && (
            <Link to={`/benchmark?run=${run.id}`} className="font-medium text-[var(--color-accent)] hover:underline whitespace-nowrap" data-testid={`results-link-${run.id}`}>
              Résultats →
            </Link>
          )}
          {(run.status === 'CANCELLED' || run.status === 'INTERRUPTED') && (
            <Link to={`/monitor?run=${run.id}`} className="underline text-[var(--color-text-secondary)] hover:text-[var(--color-accent)] whitespace-nowrap" data-testid={`partial-results-link-${run.id}`}>
              {t('campaigns.partial_results', { ns: 'ui' })}
            </Link>
          )}
          {/* Snapshot toggle (F) */}
          {hasSnapshot && isTerminal && (
            <button
              type="button"
              onClick={onToggleSnapshot}
              className="inline-flex items-center gap-1 text-[var(--color-text-secondary)] hover:text-[var(--color-accent)]"
              data-testid={`toggle-snapshot-${run.id}`}
            >
              {snapshotExpanded ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
              Snapshot
            </button>
          )}
        </div>
      </div>

      {/* Instruction CLI si ADAPTER_READY (D-36) */}
      {run.status === 'ADAPTER_READY' && (
        <div className="mt-2 flex items-center gap-2 flex-wrap" data-testid="adapter-ready-cli-instruction">
          {orchestratorMode === 'auto' ? (
            <span className="text-yellow-300">
              <Terminal size={11} className="inline mr-1" aria-hidden="true" />
              Adaptateur prêt — démarrage automatique dans les 60 s.
            </span>
          ) : (
            <div className="space-y-1">
              <span className="text-yellow-400 flex items-center gap-1">
                <Terminal size={11} aria-hidden="true" />
                En attente de lancement CLI manuel :
              </span>
              {cliCommand && (
                <div className="flex items-center gap-2">
                  <code className="font-mono text-xs bg-[var(--color-bg-elevated)] px-2 py-0.5 rounded border border-[var(--color-border)] text-[var(--color-text-primary)]">
                    {cliCommand}
                  </code>
                  <CopyButton text={cliCommand} />
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* RunSnapshot (F2) */}
      {snapshotExpanded && (
        <div className="mt-2 ml-2 rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3 space-y-2" data-testid={`snapshot-${run.id}`}>
          {snapshot === undefined && (
            <p className="text-xs text-[var(--color-text-secondary)]">Chargement…</p>
          )}
          {snapshot === null && (
            <p className="text-xs text-[var(--color-text-secondary)]">Snapshot non disponible pour ce run.</p>
          )}
          {snapshot && (
            <>
              <p className="text-xs font-semibold text-[var(--color-text-primary)]">Snapshot immuable</p>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                <SnapshotField label="Adaptateur" value={snapshot.adapterType} />
                <SnapshotField label="Version adaptateur" value={snapshot.adapterVersion} />
                <SnapshotField label="Version CRS" value={snapshot.crsVersion} />
                <SnapshotField label="Mode cible" value={snapshot.targetMode} />
                <SnapshotField label="Profil runtime" value={snapshot.runtimeProfile} />
              </dl>
              {snapshot.wafImageDigest && (
                <div>
                  <p className="text-xs text-[var(--color-text-secondary)] font-medium">Image WAF (SHA-256)</p>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span className="font-mono text-xs text-[var(--color-text-primary)] break-all">{snapshot.wafImageDigest}</span>
                    <CopyButton text={snapshot.wafImageDigest} />
                  </div>
                </div>
              )}
              {snapshot.targetImageDigest && (
                <div>
                  <p className="text-xs text-[var(--color-text-secondary)] font-medium">Image cible (SHA-256)</p>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span className="font-mono text-xs text-[var(--color-text-primary)] break-all">{snapshot.targetImageDigest}</span>
                    <CopyButton text={snapshot.targetImageDigest} />
                  </div>
                </div>
              )}
              {snapshot.configData && (
                <div>
                  <p className="text-xs text-[var(--color-text-secondary)] font-medium mb-1">Configuration WAF effective</p>
                  <pre className="max-h-40 overflow-y-auto rounded border border-[var(--color-border)] bg-black/20 p-2 text-xs font-mono text-[var(--color-text-primary)]" data-testid={`config-data-${run.id}`}>
                    {(() => {
                      try { return JSON.stringify(JSON.parse(snapshot.configData!), null, 2) }
                      catch { return snapshot.configData }
                    })()}
                  </pre>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}

function SnapshotField({ label, value }: { label: string; value?: string | null }) {
  return (
    <>
      <dt className="text-[var(--color-text-secondary)]">{label}</dt>
      <dd className="text-[var(--color-text-primary)]">{value ?? '—'}</dd>
    </>
  )
}

// ── RunSpecRow ─────────────────────────────────────────────────────────────────

interface RunSpecRowProps {
  index: number
  spec: RunSpec
  adapters: Array<{ id: string; name: string; version?: string; adapterType: string }>
  canRemove: boolean
  onUpdate: (patch: Partial<RunSpec>) => void
  onRemove: () => void
  onRegisterAdapter: (a: { id: string; name: string; version?: string; adapterType: string }) => void
}

function RunSpecRow({ index, spec, adapters, canRemove, onUpdate, onRemove, onRegisterAdapter }: RunSpecRowProps) {
  const isPathC = spec.executionPath === 'C'

  // Adaptateurs valides pour le chemin sélectionné (B2)
  const validAdapters = isPathC
    ? []
    : adapters.filter((a) => ADAPTERS_FOR_PATH[spec.executionPath]?.has(a.adapterType))

  return (
    <div className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3 space-y-2" data-testid={`run-spec-${index}`}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-[var(--color-text-secondary)]">Run {index + 1}</span>
        {canRemove && (
          <button type="button" onClick={onRemove} className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)]" data-testid={`remove-run-spec-${index}`}>
            <X size={12} />
          </button>
        )}
      </div>

      <div className="grid grid-cols-3 gap-2">
        {/* Chemin expérimental */}
        <div>
          <label className="block text-xs text-[var(--color-text-secondary)] mb-0.5">Chemin</label>
          <select
            value={spec.executionPath}
            onChange={(e) => onUpdate({ executionPath: e.target.value })}
            className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
            data-testid={`path-select-${index}`}
          >
            <option value="A">A — WAF actif</option>
            <option value="B">B — WAF transparent</option>
            <option value="C">C — Baseline directe</option>
          </select>
        </div>

        {/* Moteur WAF (désactivé pour chemin C) */}
        <div>
          <label className="block text-xs text-[var(--color-text-secondary)] mb-0.5">Moteur WAF</label>
          {isPathC ? (
            <div className="rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-secondary)]" data-testid={`adapter-select-${index}`}>
              Aucun — baseline directe
            </div>
          ) : validAdapters.length === 0 ? (
            <AdapterRegister onRegistered={onRegisterAdapter} compact />
          ) : (
            <select
              value={spec.adapterType ?? ''}
              onChange={(e) => onUpdate({ adapterType: e.target.value || null })}
              className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
              data-testid={`adapter-select-${index}`}
            >
              {validAdapters.map((a) => (
                <option key={a.adapterType} value={a.adapterType}>
                  {a.name}{a.version ? ` ${a.version}` : ''}
                </option>
              ))}
            </select>
          )}
        </div>

        {/* Mode cible */}
        <div>
          <label className="block text-xs text-[var(--color-text-secondary)] mb-0.5">Mode cible</label>
          <select
            value={spec.targetMode}
            onChange={(e) => onUpdate({ targetMode: e.target.value })}
            className="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)]"
            data-testid={`target-mode-select-${index}`}
          >
            <option value="simulate">simulate</option>
            <option value="observe">observe</option>
            <option value="secure">secure</option>
          </select>
        </div>
      </div>
    </div>
  )
}

// ── RunStatusBadge ─────────────────────────────────────────────────────────────

function RunStatusBadge({ status }: { status: string }) {
  const { t } = useTranslation('domains')

  const config: Record<string, { key: string; cls: string }> = {
    PENDING: { key: 'waf.run_pending', cls: 'border-gray-700/60 text-gray-400' },
    ADAPTER_READY: { key: 'waf.run_adapter_ready', cls: 'border-yellow-700/60 text-yellow-400' },
    RUNNING: { key: 'waf.run_running', cls: 'border-blue-700/60 text-blue-400' },
    COMPLETED: { key: 'waf.run_completed', cls: 'border-green-700/60 text-green-400' },
    FAILED: { key: 'waf.run_failed', cls: 'border-red-700/60 text-red-400' },
    INTERRUPTED: { key: 'waf.run_interrupted', cls: 'border-orange-700/60 text-orange-400' },
    CANCELLED: { key: 'waf.run_cancelled', cls: 'border-gray-700/60 text-gray-500' },
  }

  const cfg = config[status] ?? { key: 'waf.run_pending', cls: 'border-gray-700/60 text-gray-400' }

  return (
    <span className={`rounded-full border px-2 py-0.5 text-xs ${cfg.cls}`} data-testid={`status-badge-${status}`}>
      {t(cfg.key)}
    </span>
  )
}

// ── AdapterRegister ────────────────────────────────────────────────────────────

const ADAPTER_ENGINES = [
  { label: 'ModSecurity CRS', adapterType: 'modsecurity-crs' },
  { label: 'Coraza CRS', adapterType: 'coraza-crs' },
]

function AdapterRegister({
  onRegistered,
  compact = false,
}: {
  onRegistered: (a: { id: string; name: string; version?: string; adapterType: string }) => void
  compact?: boolean
}) {
  const [loading, setLoading] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function register(adapterType: string, label: string) {
    setLoading(adapterType)
    setError(null)
    try {
      const adapter = await apiFetch<{ id: string; name: string; adapterType: string }>(
        '/api/adapters',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: label, adapterType, contractVersion: '1.0' }),
        },
      )
      onRegistered(adapter)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur')
    } finally {
      setLoading(null)
    }
  }

  if (compact) {
    return (
      <div className="flex gap-1" data-testid="adapter-empty-message">
        {ADAPTER_ENGINES.map(({ label, adapterType }) => (
          <button
            key={adapterType}
            type="button"
            onClick={() => register(adapterType, label)}
            disabled={loading !== null}
            className="rounded border border-amber-700/60 px-2 py-0.5 text-xs text-amber-300 hover:bg-amber-950/40 disabled:opacity-50"
          >
            {loading === adapterType ? '…' : label.replace(' CRS', '')}
          </button>
        ))}
        {error && <span className="text-xs text-[var(--color-sev-critical)]">{error}</span>}
      </div>
    )
  }

  return (
    <div className="rounded-md border border-amber-700/60 bg-amber-950/20 p-3 space-y-3" data-testid="adapter-empty-message">
      <div className="flex items-center gap-2">
        <AlertCircle size={14} className="text-amber-400 shrink-0" aria-hidden="true" />
        <p className="text-xs font-medium text-amber-300">Aucun moteur WAF enregistré</p>
      </div>
      <p className="text-xs text-[var(--color-text-secondary)]">
        Enregistrez le moteur démarré avec <code className="font-mono">./start-v1.sh</code>.
      </p>
      <div className="flex gap-2">
        {ADAPTER_ENGINES.map(({ label, adapterType }) => (
          <button
            key={adapterType}
            type="button"
            onClick={() => register(adapterType, label)}
            disabled={loading !== null}
            className="rounded-md border border-amber-700/60 px-3 py-1.5 text-xs font-medium text-amber-300 hover:bg-amber-950/40 disabled:opacity-50"
          >
            {loading === adapterType ? '…' : label}
          </button>
        ))}
      </div>
      {error && <p className="text-xs text-[var(--color-sev-critical)]">{error}</p>}
    </div>
  )
}
