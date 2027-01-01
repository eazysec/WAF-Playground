// src/frontend/src/fixtures/index.ts — Données synthétiques mode démonstration (T-07-A)
//
// Toutes les structures portent { _simulated: true } (D-29-C, A-07-1).
// Ces fixtures sont utilisées uniquement quand VITE_DATA_MODE=simulated.
// Aucun appel réseau réel n'est effectué en mode simulated.

export const _SIMULATED = true as const

// ── Santé et état système ─────────────────────────────────────────────────────

export const simulatedHealth = {
  _simulated: _SIMULATED,
  status: 'healthy',
  waf_adapter: 'modsecurity',
  waf_version: '3.0.12',
  vm_profile: 'recommended',
  watchdog: {
    status: 'HEALTHY',
    last_heartbeat: '2026-12-21T10:00:00Z',
    causes: [],
  },
  isolation: {
    status: 'HEALTHY',
    last_check: '2026-12-21T10:00:00Z',
  },
  waf_capabilities: {
    available: ['detection', 'prevention', 'logging'],
    adapter_type: 'modsecurity-crs',
  },
} as const

export const simulatedHealthWatchdogFailed = {
  ...simulatedHealth,
  watchdog: {
    status: 'FAILED',
    last_heartbeat: '2026-12-21T09:50:00Z',
    causes: ['network_isolation_failed'],
  },
} as const

// ── Adaptateurs ────────────────────────────────────────────────────────────────

export const simulatedAdapters = {
  _simulated: _SIMULATED,
  active: {
    id: 'modsecurity',
    name: 'ModSecurity',
    version: '3.0.12',
    mode: 'enforcement',
    status: 'healthy',
    capabilities: ['detection', 'prevention', 'logging'],
  },
  available: [
    { id: 'modsecurity', name: 'ModSecurity', version: '3.0.12', adapterType: 'modsecurity-crs' },
    { id: 'coraza', name: 'Coraza', version: '3.1.0', adapterType: 'coraza-crs' },
  ],
} as const

// ── Scénarios ──────────────────────────────────────────────────────────────────

export const simulatedScenarios = {
  _simulated: _SIMULATED,
  items: [
    {
      id: 'WAF-SQLI-001',
      name: 'WAF-SQLI-001',
      classification: 'malicious',
      validated: true,
      description: 'Injection SQL basique via paramètre GET',
    },
    {
      id: 'WAF-XSS-001',
      name: 'WAF-XSS-001',
      classification: 'malicious',
      validated: true,
      description: 'XSS réfléchi dans un en-tête HTTP',
    },
    {
      id: 'WAF-BENIGN-001',
      name: 'WAF-BENIGN-001',
      classification: 'benign',
      validated: true,
      description: 'Requête légitime de référence',
    },
    {
      id: 'WAF-SQLI-003',
      name: 'WAF-SQLI-003',
      classification: 'unknown',
      validated: false,
      description: 'Charge malicious/unknown — validation humaine requise',
    },
    {
      id: 'WAF-AMBIG-001',
      name: 'WAF-AMBIG-001',
      classification: 'ambiguous',
      validated: false,
      description: 'Charge ambiguë — hors matrices de détection/prévention',
    },
  ],
} as const

// ── Campagnes ──────────────────────────────────────────────────────────────────

export const simulatedCampaigns = {
  _simulated: _SIMULATED,
  items: [
    {
      id: 'camp-demo-01',
      name: 'Campagne démonstration A',
      status: 'COMPLETED',
      created_at: '2026-12-20T14:00:00Z',
      runs: [
        {
          id: 'run-demo-01',
          campaign_id: 'camp-demo-01',
          adapter_type: 'modsecurity-crs',
          execution_path: 'A',
          target_mode: 'simulate',
          execution_id: 'exec-demo-01',
          status: 'COMPLETED',
          heartbeat_at: null,
          reserved_at: '2026-12-20T14:00:10Z',
          completed_at: '2026-12-20T14:30:00Z',
          created_at: '2026-12-20T14:00:05Z',
          run_snapshot_id: null,
          experiment_id: null,
          experiment_order: null,
          metrics: {
            recall_det: 0.92,
            fpr_det: 0.04,
            na_reason: null,
          },
          data_completeness: 'complete',
        },
      ],
    },
    {
      id: 'camp-demo-02',
      name: 'Campagne démonstration B',
      status: 'COMPLETED',
      created_at: '2026-12-21T09:00:00Z',
      runs: [
        {
          id: 'run-demo-02',
          campaign_id: 'camp-demo-02',
          adapter_type: 'coraza-crs',
          execution_path: 'A',
          target_mode: 'simulate',
          execution_id: 'exec-demo-02',
          status: 'COMPLETED',
          heartbeat_at: null,
          reserved_at: '2026-12-21T09:00:10Z',
          completed_at: '2026-12-21T09:30:00Z',
          created_at: '2026-12-21T09:00:05Z',
          run_snapshot_id: null,
          experiment_id: null,
          experiment_order: null,
          metrics: {
            recall_det: 0.88,
            fpr_det: 0.02,
            na_reason: null,
          },
          data_completeness: 'complete',
        },
      ],
    },
  ],
} as const

// ── Orchestrateur ──────────────────────────────────────────────────────────────

export const simulatedOrchestratorStatus = {
  _simulated: _SIMULATED,
  mode: 'auto' as 'auto' | 'manual',
} as const

// ── Expérience comparative simulée ─────────────────────────────────────────────
// Expérience 3 runs : ModSecurity/A/simulate, Coraza/A/simulate, baseline/C

export const simulatedExperiment = {
  _simulated: _SIMULATED,
  id: 'exp-demo-01',
  name: 'Expérience comparative ModSec vs Coraza',
  status: 'RUNNING',
  created_at: '2026-12-30T10:00:00Z',
  updated_at: '2026-12-30T10:00:30Z',
  runs: [
    {
      id: 'run-exp-01',
      campaign_id: 'camp-demo-01',
      adapter_type: 'modsecurity-crs',
      execution_path: 'A',
      target_mode: 'simulate',
      execution_id: 'exec-exp-01',
      status: 'COMPLETED' as const,
      heartbeat_at: null,
      reserved_at: '2026-12-30T10:01:00Z',
      completed_at: '2026-12-30T10:15:00Z',
      created_at: '2026-12-30T10:00:05Z',
      run_snapshot_id: 'snap-exp-01',
      experiment_id: 'exp-demo-01',
      experiment_order: 0,
    },
    {
      id: 'run-exp-02',
      campaign_id: 'camp-demo-01',
      adapter_type: 'coraza-crs',
      execution_path: 'A',
      target_mode: 'simulate',
      execution_id: 'exec-exp-02',
      status: 'ADAPTER_READY' as const,
      heartbeat_at: null,
      reserved_at: null,
      completed_at: null,
      created_at: '2026-12-30T10:00:06Z',
      run_snapshot_id: 'snap-exp-02',
      experiment_id: 'exp-demo-01',
      experiment_order: 1,
    },
    {
      id: 'run-exp-03',
      campaign_id: 'camp-demo-01',
      adapter_type: 'none',
      execution_path: 'C',
      target_mode: 'simulate',
      execution_id: 'exec-exp-03',
      status: 'PENDING' as const,
      heartbeat_at: null,
      reserved_at: null,
      completed_at: null,
      created_at: '2026-12-30T10:00:07Z',
      run_snapshot_id: null,
      experiment_id: 'exp-demo-01',
      experiment_order: 2,
    },
  ],
} as const

// ── Comparaison D-46 simulée ────────────────────────────────────────────────────

export const simulatedCompare = {
  _simulated: _SIMULATED,
  run_id_a: 'run-exp-01',
  run_id_b: 'run-exp-02',
  comparability: {
    status: 'comparable_with_reservations' as const,
    reasons: ['different_adapter_version'],
  },
  study_variable_differences: {
    adapter_type: { a: 'modsecurity-crs', b: 'coraza-crs' },
  },
  data_completeness_a: 'complete',
  data_completeness_b: 'partial',
  metrics_a: {
    detection: {
      recall: { value: 0.92, numerator: 23, denominator: 25, na_reason: null },
      fpr: { value: 0.04, numerator: 2, denominator: 50, na_reason: null },
    },
    prevention: {
      recall: { value: 0.88, numerator: 22, denominator: 25, na_reason: null },
      fpr: { value: 0.02, numerator: 1, denominator: 50, na_reason: null },
    },
  },
  metrics_b: {
    detection: {
      recall: { value: 0.84, numerator: 21, denominator: 25, na_reason: null },
      fpr: { value: 0.06, numerator: 3, denominator: 50, na_reason: null },
    },
    prevention: {
      recall: { value: 0.80, numerator: 20, denominator: 25, na_reason: null },
      fpr: { value: 0.04, numerator: 2, denominator: 50, na_reason: null },
    },
  },
} as const

// ── Métriques d'expérience comparative (overhead A/B/C) ───────────────────────

export const simulatedExperimentMetrics = {
  _simulated: _SIMULATED,
  experiment_id: 'exp-demo-01',
  comparisons: [
    {
      paths: ['A', 'C'] as [string, string],
      run_ids: ['run-exp-01', 'run-exp-03'] as [string, string],
      comparability: 'comparable',
      comparabilityReasons: [] as string[],
      relative_overhead: {
        value: 0.18,
        sample_size: 15,
        method: 'median_paired_relative_overhead',
        na_reason: null as string | null,
      },
    },
  ],
} as const

// ── Métriques run ──────────────────────────────────────────────────────────────

export const simulatedMetrics = {
  _simulated: _SIMULATED,
  run_id: 'run-demo-01',
  detection: {
    recall: { value: 0.92, numerator: 23, denominator: 25, na_reason: null },
    fpr: { value: 0.04, numerator: 2, denominator: 50, na_reason: null },
  },
  prevention: {
    recall: { value: 0.88, numerator: 22, denominator: 25, na_reason: null },
    fpr: { value: 0.02, numerator: 1, denominator: 50, na_reason: null },
  },
  latencies: {
    blocked: { p50: 12, p95: 45, p99: 120, sample_size: 22, low_sample: false, percentile_method: 'nearest' },
    passing: { p50: 18, p95: 55, p99: 130, sample_size: 50, low_sample: false, percentile_method: 'nearest' },
    error: { p50: null, p95: null, p99: null, sample_size: 0, low_sample: true, percentile_method: 'nearest' },
  },
  unknowns: { count: 1, reasons: ['partial_telemetry'] },
  coverage: {
    covered: 24,
    total: 25,
    by_matrix: { detection: { evaluated: 24 }, prevention: { evaluated: 20 } },
  },
  unattributed_events: { no_matching_request: 3 } as Record<string, number>,
  data_completeness: 'complete',
  comparability: { status: 'comparable', reasons: [] as string[] },
} as const

// Variante : runs non comparables (corpus différent, version adaptateur différente)
export const simulatedMetricsNotComparable = {
  ...simulatedMetrics,
  data_completeness: 'partial',
  comparability: { status: 'not_comparable', reasons: ['different_corpus', 'different_adapter_version'] },
} as const

// ── Événements Studio D5 ───────────────────────────────────────────────────────

export const simulatedEvents = {
  _simulated: _SIMULATED,
  run_id: 'run-demo-01',
  events: [
    {
      id: 'evt-001',
      correlation_id: 'corr-abc-001',
      source: 'runner',
      component_id: 'runner-01',
      event_type: 'REQUEST_SENT',
      direction: 'outbound',
      processing_stage: 'pre_waf',
      detection_status: null,
      action: null,
      provenance: 'OBSERVED',
      correlation_quality: 'direct',
      masked_at: null,
      timestamp: '2026-12-21T10:01:00.100Z',
      observation_limits: null,
    },
    {
      id: 'evt-002',
      correlation_id: 'corr-abc-001',
      source: 'waf',
      component_id: 'modsecurity-01',
      event_type: 'RULE_MATCH',
      direction: 'inbound',
      processing_stage: 'inspection',
      detection_status: 'detected',
      action: 'block',
      provenance: 'OBSERVED',
      correlation_quality: 'direct',
      masked_at: null,
      timestamp: '2026-12-21T10:01:00.145Z',
      observation_limits: null,
    },
    {
      id: 'evt-003',
      correlation_id: 'corr-abc-001',
      source: 'target',
      component_id: 'target-01',
      event_type: 'REQUEST_NOT_RECEIVED',
      direction: null,
      processing_stage: null,
      detection_status: null,
      action: null,
      provenance: 'INFERRED',
      correlation_quality: 'indirect',
      masked_at: null,
      timestamp: '2026-12-21T10:01:00.150Z',
      observation_limits: 'Non-réception inférée depuis la décision WAF',
    },
  ],
} as const

// ── Checkpoints ────────────────────────────────────────────────────────────────
//
// GET /api/checkpoints → list[CheckpointResponse] (tableau JSON, pas d'enveloppe).
// Champs camelCase : alias_generator=to_camel dans le schéma Pydantic (LOT-05).
// protected=true sur les rôles factory/instructor (D-38).

export const simulatedCheckpoints = [
  {
    id: 'ckpt-factory-01',
    name: 'factory-baseline',
    role: 'factory',
    protected: true,
    createdAt: '2026-12-01T00:00:00Z',
    scenarioCorpusHash: 'sha256:abc123def456',
    targetImageDigest: 'sha256:789aabbcc',
    targetMode: 'simulate',
    targetConfigSnapshot: '{}',
  },
  {
    id: 'ckpt-instructor-01',
    name: 'instructor-waf101',
    role: 'instructor',
    protected: true,
    createdAt: '2026-12-15T10:00:00Z',
    scenarioCorpusHash: 'sha256:abc123def456',
    targetImageDigest: 'sha256:789aabbcc',
    targetMode: 'simulate',
    targetConfigSnapshot: '{}',
  },
] as const

// État du lab pour la garde de création (GET /api/resets/status)
export const simulatedResetStatus = {
  _simulated: _SIMULATED,
  status: 'idle',
  activeRuns: 0,
} as const

// ── Ateliers pédagogiques ──────────────────────────────────────────────────────

export const simulatedWorkshops = {
  _simulated: _SIMULATED,
  items: [
    {
      id: 'W-01',
      title: 'Découverte du laboratoire et de son isolation',
      description: 'Découvrir l\'interface, lancer un premier run de test et lire les résultats.',
      status: 'READY',
      level: 'débutant',
      duration_min: 30,
      prerequisites: [],
      required_capabilities: [],
      requires_checkpoint: false,
      workspace: 'experimentation',
    },
    {
      id: 'W-07',
      title: 'Investigation et corrélation',
      description: 'Diagnostiquer un faux positif ou faux négatif à partir des événements WAF.',
      status: 'READY',
      level: 'intermédiaire',
      duration_min: 60,
      prerequisites: ['W-01'],
      required_capabilities: ['detection', 'logging'],
      requires_checkpoint: true,
      workspace: 'experimentation',
    },
    {
      id: 'W-08',
      title: 'Configuration, exclusions et tuning',
      description: 'Éliminer un faux positif sans introduire de faux négatif.',
      status: 'READY',
      level: 'avancé',
      duration_min: 90,
      prerequisites: ['W-07'],
      required_capabilities: ['prevention'],
      requires_checkpoint: true,
      workspace: 'experimentation',
    },
    {
      id: 'W-05',
      title: 'Analyse des décisions WAF avec le Studio',
      description: 'Inspecter le trajet d\'une requête bloquée et identifier la règle déclenchée.',
      status: 'PLANNED',
      level: 'intermédiaire',
      duration_min: 60,
      prerequisites: ['W-01'],
      required_capabilities: ['detection'],
      requires_checkpoint: false,
      workspace: 'experimentation',
    },
    {
      id: 'W-12',
      title: 'Intégration d\'une nouvelle cible — WebGoat',
      description: 'Intégrer WebGoat comme 3e cible dans le WAF Playground.',
      status: 'DRAFT',
      level: 'intermédiaire',
      duration_min: 120,
      prerequisites: ['W-01'],
      required_capabilities: [],
      requires_checkpoint: false,
      workspace: 'administration',
    },
  ],
} as const

// ── Glossaire pédagogique ──────────────────────────────────────────────────────
// 6 entrées représentatives, 1 par domaine, en français (lang=fr par défaut).

export const simulatedGlossary = {
  _simulated: _SIMULATED,
  items: [
    {
      id: 'faux-positif',
      level: 'fondamental',
      domain: 'métriques',
      term: 'Faux positif (FP)',
      definition:
        'Erreur du WAF : une requête bénigne a déclenché une réaction du WAF (alerte ou blocage selon le mode). En mode prévention, le trafic légitime est interrompu.',
      aliases: ['FP', 'faux positif', 'false positive'],
    },
    {
      id: 'waf',
      level: 'fondamental',
      domain: 'waf',
      term: 'WAF (Web Application Firewall)',
      definition:
        'Pare-feu applicatif web placé devant une application pour inspecter le trafic HTTP/HTTPS et détecter ou bloquer les requêtes malveillantes.',
      aliases: ['WAF', 'web application firewall', 'pare-feu applicatif'],
    },
    {
      id: 'modsecurity',
      level: 'fondamental',
      domain: 'outils',
      term: 'ModSecurity',
      definition:
        'Moteur WAF open-source intégré à Nginx dans le Playground. Compatible avec les règles OWASP CRS.',
      aliases: ['ModSecurity', 'modsec'],
    },
    {
      id: 'injection-sql',
      level: 'fondamental',
      domain: 'sécurité',
      term: 'Injection SQL (SQLi)',
      definition:
        "Technique d'attaque qui insère des instructions SQL malveillantes dans un champ de saisie pour manipuler la base de données d'une application.",
      aliases: ['SQLi', 'SQL injection'],
    },
    {
      id: 'checkpoint-pedagogique',
      level: 'fondamental',
      domain: 'laboratoire',
      term: 'Checkpoint pédagogique',
      definition:
        "Snapshot de l'état du laboratoire permettant de restaurer un état de référence avant de commencer un atelier.",
      aliases: ['checkpoint', 'point de contrôle'],
    },
    {
      id: 'proxy-inverse',
      level: 'fondamental',
      domain: 'réseau',
      term: 'Proxy inverse (reverse proxy)',
      definition:
        "Composant réseau placé entre les clients et les serveurs d'application. Dans le Playground, Nginx joue ce rôle devant l'application cible.",
      aliases: ['proxy inverse', 'reverse proxy'],
    },
  ],
} as const

// ── Rule Lab ───────────────────────────────────────────────────────────────────

export const simulatedWafConfig = {
  _simulated: _SIMULATED,
  paranoia_level: 1,
  rule_engine: 'blocking',
  inbound_anomaly_threshold: 5,
  exclusions: [] as string[],
  crs_version: '4.9.0',
  engine: 'Go (libcoraza)',
  custom_fragment: null as string | null,
  audit_engine: 'Off' as string,
} as const

export const simulatedWafConfigEffective = {
  _simulated: _SIMULATED,
  config: {
    paranoia_level: 1,
    rule_engine: 'blocking',
    inbound_anomaly_threshold: 5,
    exclusions: [] as string[],
    crs_version: '4.9.0',
    engine: 'Go (libcoraza)',
    custom_fragment: null as string | null,
    audit_engine: 'Off' as string,
  },
  ack: {
    applied_at: '2027-01-01T00:00:00Z' as string | null,
    in_sync: true,
  },
} as const

export const simulatedWafConfigSnapshots = [
  {
    op_id: 'op-demo-01',
    status: 'APPLIED',
    adapter_type: 'modsecurity-nginx-crs',
    created_at: '2026-12-21T10:00:00Z',
    snapshot_before: { paranoia_level: 1, exclusions: null },
    snapshot_after: { paranoia_level: 2, exclusions: null },
  },
] as const

// ── Benchmark autonome F86 ────────────────────────────────────────────────────

export const simulatedReportsList = {
  _simulated: _SIMULATED,
  items: [
    {
      runId: 'run-modsec-01',
      campaignId: 'camp-demo-01',
      campaignName: 'Campagne ModSecurity SQLi',
      experimentId: 'exp-demo-01',
      executionPath: 'A',
      adapterType: 'modsecurity-crs',
      targetMode: 'simulate',
      completedAt: '2027-01-01T10:00:00Z',
      dataCompleteness: 'complete',
      htmlUrl: '/api/runs/run-modsec-01/reports/html',
      jsonUrl: '/api/runs/run-modsec-01/reports/json',
      snapshotSummary: { paranoiaLevel: 2, crsVersion: '4.3.0', wafMode: 'blocking' },
    },
    {
      runId: 'run-coraza-01',
      campaignId: 'camp-demo-01',
      campaignName: 'Campagne ModSecurity SQLi',
      experimentId: 'exp-demo-01',
      executionPath: 'A',
      adapterType: 'coraza-crs',
      targetMode: 'simulate',
      completedAt: '2027-01-01T10:05:00Z',
      dataCompleteness: 'complete',
      htmlUrl: '/api/runs/run-coraza-01/reports/html',
      jsonUrl: '/api/runs/run-coraza-01/reports/json',
      snapshotSummary: null,
    },
    {
      runId: 'run-baseline-01',
      campaignId: 'camp-demo-01',
      campaignName: 'Campagne ModSecurity SQLi',
      experimentId: 'exp-demo-01',
      executionPath: 'C',
      adapterType: 'none',
      targetMode: 'simulate',
      completedAt: '2027-01-01T10:10:00Z',
      dataCompleteness: 'complete',
      htmlUrl: '/api/runs/run-baseline-01/reports/html',
      jsonUrl: '/api/runs/run-baseline-01/reports/json',
      snapshotSummary: null,
    },
    {
      runId: 'run-modsec-02',
      campaignId: 'camp-demo-02',
      campaignName: 'Campagne XSS Réfléchi',
      experimentId: null,
      executionPath: 'A',
      adapterType: 'modsecurity-crs',
      targetMode: 'simulate',
      completedAt: '2026-12-31T14:00:00Z',
      dataCompleteness: 'partial',
      htmlUrl: '/api/runs/run-modsec-02/reports/html',
      jsonUrl: '/api/runs/run-modsec-02/reports/json',
      snapshotSummary: { paranoiaLevel: 3, crsVersion: '4.3.0', wafMode: 'detection' },
    },
    {
      runId: 'run-coraza-02',
      campaignId: 'camp-demo-02',
      campaignName: 'Campagne XSS Réfléchi',
      experimentId: null,
      executionPath: 'B',
      adapterType: 'coraza-crs',
      targetMode: 'simulate',
      completedAt: '2026-12-31T14:30:00Z',
      dataCompleteness: 'unknown',
      htmlUrl: '/api/runs/run-coraza-02/reports/html',
      jsonUrl: '/api/runs/run-coraza-02/reports/json',
      snapshotSummary: { paranoiaLevel: 2, crsVersion: '4.3.0', wafMode: 'blocking' },
    },
  ],
  offset: 0,
  limit: 100,
} as const

export const simulatedFreeCompare = {
  _simulated: _SIMULATED,
  runA: { id: 'run-modsec-02', startedAt: null, completedAt: '2026-12-31T14:00:00Z', configSnapshotId: 'snap-m2', executionPath: 'A' },
  runB: { id: 'run-coraza-02', startedAt: null, completedAt: '2026-12-31T14:30:00Z', configSnapshotId: null, executionPath: 'B' },
  configDiff: { paranoia_level: { a: 3, b: 2 }, exclusionsAdded: ['942100'], exclusionsRemoved: [] },
  comparability: 'comparable_with_reservations',
  comparabilityReasons: ['different_adapter_version'],
  studyVariableDifferences: {
    adapter_type: { a: 'modsecurity-crs', b: 'coraza-crs' },
  },
  effectiveScope: {
    scenarioIdsA: ['WAF-SQLI-001', 'WAF-XSS-001'],
    scenarioIdsB: ['WAF-SQLI-001', 'WAF-XSS-001'],
    commonScenarioIds: ['WAF-SQLI-001', 'WAF-XSS-001'],
    isPartialA: false,
    isPartialB: false,
    nonPairableExecutions: 0,
    proofReferences: [],
  },
  metrics: {
    detection: {
      ratios: {
        recallDet: { a: 0.92, b: 0.84, naReasonA: null as string | null, naReasonB: null as string | null },
        fprDet: { a: 0.04, b: 0.06, naReasonA: null as string | null, naReasonB: null as string | null },
      },
    },
    prevention: {
      ratios: {
        recallPrev: { a: 0.88, b: 0.80, naReasonA: null as string | null, naReasonB: null as string | null },
        fprPrev: { a: 0.02, b: 0.04, naReasonA: null as string | null, naReasonB: null as string | null },
      },
    },
    latency: {
      blockedP50Ms: { a: 10, b: 12, naReasonA: null as string | null, naReasonB: null as string | null },
      blockedP95Ms: { a: 25, b: 28, naReasonA: null as string | null, naReasonB: null as string | null },
      blockedP99Ms: { a: 50, b: 55, naReasonA: null as string | null, naReasonB: null as string | null },
      passedP50Ms: { a: 15, b: 18, naReasonA: null as string | null, naReasonB: null as string | null },
      passedP95Ms: { a: 30, b: 35, naReasonA: null as string | null, naReasonB: null as string | null },
      passedP99Ms: { a: 60, b: 65, naReasonA: null as string | null, naReasonB: null as string | null },
    },
  },
  dataCompleteness: { runA: 'complete', runB: 'complete' },
} as const

// ── Rapports ───────────────────────────────────────────────────────────────────

export const simulatedReports = {
  _simulated: _SIMULATED,
  items: [
    {
      run_id: 'run-demo-01',
      data_completeness: 'complete',
      html_content: '<h1>Rapport de démonstration</h1><p>Run : run-demo-01. Résultats complets. Recall détection : 92 %. TFP : 4 %.</p>',
      json_available: true,
    },
    {
      run_id: 'run-demo-02',
      data_completeness: 'partial',
      html_content: '<h1>Rapport partiel</h1><p>Run : run-demo-02. Données partielles — collecte interrompue.</p>',
      json_available: true,
    },
  ],
} as const
