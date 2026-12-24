import { useState } from 'react'
import { Link } from 'react-router-dom'
import './Investigation.css'
import { RequestJourney, type RequestState } from '@/components/app/RequestJourney'
import { UnknownIndicator } from '@/components/app/UnknownIndicator'
import { PageHeader } from '@/components/app/PageHeader'
import type { JourneyData, JourneyRule } from '@/lib/journey'
import { STATE_COLORS, STATE_LABELS, CONFIDENCE_LABELS } from '@/lib/journey'

// ─── Données fictives ─────────────────────────────────────────────────────────

function makeData(state: RequestState): JourneyData {
  const blocked  = state === 'blocked'
  const detected = state === 'detected'
  const unknown  = state === 'unknown'
  const allowed  = state === 'allowed'

  return {
    request: {
      id: 'REQ-2847', campaignId: 'CAMP-SQLi-01',
      method: 'GET',
      uri: allowed ? '/api/users/42' : '/.%67it/config',
      originalPath: allowed || unknown ? undefined : '/.%67it/config',
      normalizedPath: allowed || unknown ? undefined : '/.git/config',
      headers: {
        Host: 'app.local:8080',
        'User-Agent': 'waf-runner/1.0',
        Accept: 'text/plain',
      },
    },
    waf: {
      engine: 'ModSecurity', version: '3.0.12',
      rulesTriggered: (allowed || unknown) ? [] : [
        {
          id: 'rule-930130', description: 'Restricted File Access Attempt',
          role: 'contribution', score: 5, phase: 2,
          evidence: '/.%67it/config', owaspRef: 'A05:2021', cweRef: 'CWE-22',
        },
        ...(blocked ? [{
          id: 'rule-949110', description: 'Inbound Anomaly Score Exceeded',
          role: 'evaluation' as const, phase: 2, evidence: 'score 5 ≥ seuil 5',
        }] : []),
      ],
      anomalyScore: allowed ? 0 : unknown ? undefined : 5,
      anomalyThreshold: unknown ? undefined : 5,
      decision: state,
      decisionConfidence: unknown ? 'unknown' : blocked ? 'confirmed' : 'inferred',
      decisionReason: blocked
        ? 'Score d\'anomalie (5) égal au seuil. Réponse WAF 403 retournée au runner.'
        : detected
        ? 'Score (5) au seuil (5). Le mode détection seule permet la transmission.'
        : unknown
        ? 'Aucun signal WAF. Code HTTP 403 reçu — origine non confirmée.'
        : 'Score nul. Aucune règle déclenchée. Trafic autorisé.',
    },
    target: {
      url: 'app.local:8080',
      reached: blocked ? false : unknown ? null : true,
      reachedConfidence: unknown ? 'unknown' : 'inferred',
    },
    response: {
      statusCode: allowed || detected ? 200 : 403,
      source: blocked ? 'waf' : (allowed || detected) ? 'target' : 'unknown',
      sourceConfidence: blocked ? 'confirmed' : (allowed || detected) ? 'inferred' : 'unknown',
      headers: blocked
        ? { 'Content-Type': 'text/html', 'X-WAF-Action': 'block' }
        : allowed ? { 'Content-Type': 'application/json' } : undefined,
      bodyExcerpt: blocked
        ? '<!DOCTYPE html>…403 Forbidden — ModSecurity…'
        : allowed
        ? '{"id":42,"name":"Alice"}'
        : detected
        ? 'OK'
        : undefined,
    },
  }
}

// ─── Panneaux inférieurs ──────────────────────────────────────────────────────

function PanelSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="inv-section">
      <div className="inv-section-title">{title}</div>
      {children}
    </div>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="inv-row">
      <span className="inv-row-label">{label}</span>
      <span className="inv-row-value">{value ?? <UnknownIndicator />}</span>
    </div>
  )
}

function MonoBlock({ children }: { children: React.ReactNode }) {
  return <div className="inv-mono">{children}</div>
}

function ConfidencePill({ level }: { level: 'confirmed' | 'inferred' | 'unknown' }) {
  const c = { confirmed: '#22c55e', inferred: '#eab308', unknown: '#6b7280' }[level]
  return (
    <span
      className="inv-pill"
      style={{ border: `1px solid ${c}40`, color: c, background: `${c}12` }}
    >
      {CONFIDENCE_LABELS[level]}
    </span>
  )
}

function RuleRow({ rule }: { rule: JourneyRule }) {
  return (
    <div className="inv-rule">
      <div className="inv-rule-header">
        <code className="inv-rule-id">{rule.id}</code>
        <span className="inv-rule-meta">
          {rule.role === 'evaluation' ? 'Évaluation du seuil' : rule.score != null ? `Contribution : +${rule.score}` : null}
          {rule.phase != null && ` · Phase ${rule.phase}`}
        </span>
      </div>
      {rule.description && (
        <div className="inv-rule-desc" style={{ marginBottom: rule.evidence ? 4 : 0 }}>
          {rule.description}
        </div>
      )}
      {rule.evidence && (
        <code className="inv-rule-evidence">{rule.evidence}</code>
      )}
      {(rule.owaspRef || rule.cweRef) && (
        <div className="inv-rule-tags">
          {rule.owaspRef && <span className="inv-rule-tag">OWASP {rule.owaspRef}</span>}
          {rule.cweRef && <span className="inv-rule-tag">{rule.cweRef}</span>}
        </div>
      )}
    </div>
  )
}

/** Panneau Runner — ce qui a été envoyé et reçu en retour */
function RunnerPanel({ data }: { data: JourneyData }) {
  const { request, response } = data

  return (
    <div className="inv-panel">
      <PanelSection title="Runner — Envoi">
        {/* Méthode + ressource en avant */}
        <div className="inv-request-header">
          <code className="inv-method">{request.method}</code>
          <code className="inv-uri">{request.uri}</code>
        </div>

        {request.originalPath && request.normalizedPath &&
          request.originalPath !== request.normalizedPath && (
          <>
            <Row label="Chemin brut (WAF)" value={<code style={{ color: '#fbbf24' }}>{request.originalPath}</code>} />
            <Row label="Transformation" value={<code style={{ color: '#94a3b8' }}>{request.normalizedPath}</code>} />
            <div className="inv-norm-warning">
              ⚠ Écart de normalisation — WAF-NORM-001
            </div>
          </>
        )}

        {request.headers && Object.keys(request.headers).length > 0 && (
          <div style={{ marginTop: 6 }}>
            <div className="inv-sublabel">En-têtes</div>
            <MonoBlock>
              {Object.entries(request.headers).map(([k, v]) => (
                <div key={k}><span style={{ color: '#67e8f9' }}>{k}</span>: {v}</div>
              ))}
            </MonoBlock>
          </div>
        )}

        {request.bodyExcerpt && (
          <div style={{ marginTop: 6 }}>
            <div className="inv-sublabel">Corps</div>
            <MonoBlock>{request.bodyExcerpt}</MonoBlock>
          </div>
        )}
      </PanelSection>

      <PanelSection title="Réponse reçue">
        <Row
          label="Code HTTP"
          value={response.statusCode != null
            ? <strong style={{ fontSize: 12 }}>{response.statusCode}</strong>
            : <UnknownIndicator />}
        />
        <Row
          label="Source"
          value={
            <span style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
              {response.source === 'unknown'
                ? <UnknownIndicator label="Non confirmée" />
                : <span style={{ color: response.source === 'waf' ? '#ef4444' : '#22c55e' }}>
                    {response.source === 'waf' ? 'WAF (blocage)' : 'Application cible'}
                  </span>}
              <ConfidencePill level={response.sourceConfidence} />
            </span>
          }
        />
        {response.latencyMs != null && <Row label="Latence totale" value={`${response.latencyMs} ms`} />}
        {response.headers && (
          <div style={{ marginTop: 6 }}>
            <div className="inv-sublabel">En-têtes de réponse</div>
            <MonoBlock>
              {Object.entries(response.headers).map(([k, v]) => (
                <div key={k}><span style={{ color: '#67e8f9' }}>{k}</span>: {v}</div>
              ))}
            </MonoBlock>
          </div>
        )}
        {response.bodyExcerpt && (
          <div style={{ marginTop: 6 }}>
            <div className="inv-sublabel">Corps (extrait)</div>
            <MonoBlock>{response.bodyExcerpt}</MonoBlock>
          </div>
        )}
        {response.source === 'unknown' && (
          <div className="inv-note">
            Un code HTTP 403 ne prouve pas que le WAF a bloqué. Un signal explicite est requis.
          </div>
        )}
      </PanelSection>
    </div>
  )
}

/** Panneau ModSecurity — décision WAF, motif, score, règles */
function WafPanel({ data }: { data: JourneyData }) {
  const { waf } = data
  const stateColor = STATE_COLORS[waf.decision]

  return (
    <div className="inv-panel">
      <PanelSection title={`${waf.engine}${waf.version ? ` v${waf.version}` : ''} — Décision`}>
        {/* Décision en avant */}
        <div
          className="inv-decision"
          style={{ background: `${stateColor}0d`, border: `1px solid ${stateColor}30` }}
        >
          <div className="inv-decision-header" style={{ marginBottom: waf.decisionReason ? 4 : 0 }}>
            <span className="inv-decision-label" style={{ color: stateColor }}>{STATE_LABELS[waf.decision]}</span>
            <ConfidencePill level={waf.decisionConfidence} />
          </div>
          {waf.decisionReason && (
            <div className="inv-decision-reason">{waf.decisionReason}</div>
          )}
        </div>

        {waf.anomalyScore != null && (
          <Row
            label="Score d'anomalie"
            value={
              <span>
                <strong style={{ color: stateColor }}>{waf.anomalyScore}</strong>
                {waf.anomalyThreshold != null && (
                  <span style={{ color: '#6b7280' }}> / seuil {waf.anomalyThreshold}</span>
                )}
              </span>
            }
          />
        )}
        {waf.processingTimeMs != null && <Row label="Temps traitement" value={`${waf.processingTimeMs} ms`} />}
      </PanelSection>

      <PanelSection title="Règles déclenchées">
        {waf.rulesTriggered.length > 0 ? (
          waf.rulesTriggered.map(rule => <RuleRow key={rule.id} rule={rule} />)
        ) : (
          <div className="inv-rule-meta" style={{ fontStyle: 'italic' }}>
            {waf.decision === 'unknown' ? 'Déclenchement des règles inconnu.' : 'Aucune règle relevée dans cette simulation.'}
          </div>
        )}
      </PanelSection>
    </div>
  )
}

/** Panneau Target App — réception en premier, URL, source d'observation */
function CiblePanel({ data }: { data: JourneyData }) {
  const { target, waf } = data
  const receptionUnknown = target.reached == null
  const receptionReceived = target.reached === true
  const receptionColor = receptionUnknown ? '#6b7280' : receptionReceived ? '#22c55e' : '#ef4444'
  const receptionLabel = receptionUnknown ? 'Réception inconnue' : receptionReceived ? 'Atteinte' : 'Non atteinte'

  return (
    <div className="inv-panel">
      <PanelSection title="Target App — Réception">
        {/* Réception en avant */}
        <div
          className="inv-decision"
          style={{ background: `${receptionColor}0d`, border: `1px solid ${receptionColor}30` }}
        >
          <div className="inv-decision-header" style={{ marginBottom: receptionUnknown ? 4 : 0 }}>
            <span className="inv-decision-label" style={{ color: receptionColor }}>{receptionLabel}</span>
            <ConfidencePill level={target.reachedConfidence} />
          </div>
          {receptionUnknown && (
            <div className="inv-note" style={{ marginTop: 0 }}>
              L'absence de trace ne suffit pas à conclure que la cible n'a rien reçu.
            </div>
          )}
        </div>

        <Row label="URL" value={target.url} />
        {target.processingTimeMs != null && <Row label="Temps traitement" value={`${target.processingTimeMs} ms`} />}
      </PanelSection>

      <PanelSection title="Sources de télémétrie">
        <Row label="Décision WAF" value={<ConfidencePill level={waf.decisionConfidence} />} />
        <Row label="Réception target" value={<ConfidencePill level={target.reachedConfidence} />} />
        <div className="inv-note">
          <strong style={{ color: '#8b98a9' }}>Confirmé</strong> : signal WAF explicite
          (log, en-tête, réponse signée). <strong style={{ color: '#8b98a9' }}>Inféré</strong> :
          déduit d'indices concordants. Un statut HTTP seul ne suffit pas.
        </div>
      </PanelSection>
    </div>
  )
}

// ─── Route ────────────────────────────────────────────────────────────────────

const STATES: { value: RequestState; label: string }[] = [
  { value: 'blocked',  label: 'Bloqué'   },
  { value: 'detected', label: 'Détecté'  },
  { value: 'allowed',  label: 'Autorisé' },
  { value: 'unknown',  label: 'Inconnu'  },
]

export default function Investigation() {
  const [state, setState] = useState<RequestState>('blocked')
  const [selectedNode, setSelectedNode] = useState<'runner' | 'waf' | 'target' | null>(null)
  const data = makeData(state)

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title="Analyse de requêtes"
        subtitle="Inspection détaillée du trajet requête → WAF → Target App. Données simulées à titre pédagogique."
        action={
          <Link
            to="/investigation/studio"
            className="rounded border border-sky-700 bg-sky-950 px-3 py-1.5 text-xs font-semibold text-sky-200 hover:bg-sky-900 whitespace-nowrap"
          >
            Studio : données réelles →
          </Link>
        }
      />

      {/* Zone principale : graphe + panneaux — remplit l'espace restant */}
      <div className="flex-1 min-h-0 flex flex-col gap-3 p-4 overflow-y-auto overflow-x-hidden">
        {/* Barre de contrôle : sélecteurs + badge — déplacés hors du PageHeader pour le responsive */}
        <div className="flex items-center gap-2 shrink-0">
          <div className="flex flex-1 gap-1.5">
            {STATES.map(s => {
              const active = state === s.value
              const c = STATE_COLORS[s.value]
              return (
                <button
                  key={s.value}
                  aria-pressed={active}
                  onClick={() => { setState(s.value); setSelectedNode(null) }}
                  style={{
                    flex: 1, padding: '5px 10px', borderRadius: 5, fontSize: 12, fontWeight: 600,
                    cursor: 'pointer', border: `1px solid ${active ? c : '#1f3a56'}`,
                    background: active ? `${c}18` : 'transparent',
                    color: active ? c : '#8b98a9',
                  }}
                >
                  {s.label}
                </button>
              )
            })}
          </div>
          <span
            className="text-xs text-[var(--color-text-secondary)] shrink-0"
            data-testid="simulated-badge"
          >
            Données simulées
          </span>
        </div>
        {/* Graphe — hauteur fixe, scroll horizontal si écran étroit */}
        <div className="overflow-x-auto w-full" style={{ flexShrink: 0 }}>
          <div style={{ height: 360, minWidth: 560, width: '100%' }}>
            <RequestJourney
              data={data}
              selectedNode={selectedNode}
              onSelectNode={setSelectedNode}
            />
          </div>
        </div>

        {/* 3 panneaux — un par nœud, dans l'ordre Runner → WAF → Target App */}
        <div className="flex-1 min-h-0 grid gap-3 grid-cols-3">
          <div style={{ borderRadius: 8, outline: selectedNode === 'runner' ? '2px solid #60a5fa' : undefined, outlineOffset: 2 }}>
            <RunnerPanel data={data} />
          </div>
          <div style={{ borderRadius: 8, outline: selectedNode === 'waf' ? '2px solid #60a5fa' : undefined, outlineOffset: 2 }}>
            <WafPanel data={data} />
          </div>
          <div style={{ borderRadius: 8, outline: selectedNode === 'target' ? '2px solid #60a5fa' : undefined, outlineOffset: 2 }}>
            <CiblePanel data={data} />
          </div>
        </div>
      </div>
    </main>
  )
}
