import { useState } from 'react'
import { Link } from 'react-router-dom'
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
    <div style={{ marginBottom: 14 }}>
      <div style={{
        fontSize: 10, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase',
        color: '#6b7280', marginBottom: 8, paddingBottom: 5, borderBottom: '1px solid #1e2535',
      }}>
        {title}
      </div>
      {children}
    </div>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div style={{ display: 'flex', gap: 8, marginBottom: 6, alignItems: 'flex-start' }}>
      <span style={{ color: '#8b98a9', fontSize: 11, minWidth: 115, flexShrink: 0 }}>{label}</span>
      <span style={{ color: '#cdd6e0', fontSize: 11, fontFamily: 'monospace', wordBreak: 'break-all' }}>
        {value ?? <UnknownIndicator />}
      </span>
    </div>
  )
}

function MonoBlock({ children }: { children: React.ReactNode }) {
  return (
    <div style={{
      background: '#0a0d13', border: '1px solid #2d3748', borderRadius: 5,
      padding: '8px 10px', fontFamily: 'monospace', fontSize: 11,
      color: '#cdd6e0', lineHeight: 1.6, wordBreak: 'break-all',
    }}>
      {children}
    </div>
  )
}

function ConfidencePill({ level }: { level: 'confirmed' | 'inferred' | 'unknown' }) {
  const c = { confirmed: '#22c55e', inferred: '#eab308', unknown: '#6b7280' }[level]
  return (
    <span style={{
      fontSize: 10, fontWeight: 700, padding: '2px 6px', borderRadius: 99,
      border: `1px solid ${c}40`, color: c, background: `${c}12`,
      textTransform: 'uppercase', letterSpacing: '0.05em',
    }}>
      {CONFIDENCE_LABELS[level]}
    </span>
  )
}

function RuleRow({ rule }: { rule: JourneyRule }) {
  return (
    <div style={{
      background: '#0f1117', border: '1px solid #2d3748',
      borderRadius: 5, padding: '7px 10px', marginBottom: 5,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 3 }}>
        <code style={{ color: '#06b6d4', fontSize: 11, fontWeight: 700 }}>{rule.id}</code>
        <span style={{ color: '#8b98a9', fontSize: 10 }}>
          {rule.role === 'evaluation' ? 'Évaluation du seuil' : rule.score != null ? `Contribution : +${rule.score}` : null}
          {rule.phase != null && ` · Phase ${rule.phase}`}
        </span>
      </div>
      {rule.description && (
        <div style={{ color: '#94a3b8', fontSize: 11, marginBottom: rule.evidence ? 4 : 0 }}>
          {rule.description}
        </div>
      )}
      {rule.evidence && (
        <code style={{
          display: 'block', fontSize: 10, color: '#fca5a5',
          background: '#1a0808', border: '1px solid #ef444430',
          padding: '2px 6px', borderRadius: 3, wordBreak: 'break-all',
        }}>
          {rule.evidence}
        </code>
      )}
      {(rule.owaspRef || rule.cweRef) && (
        <div style={{ display: 'flex', gap: 5, marginTop: 5 }}>
          {rule.owaspRef && (
            <span style={{ fontSize: 9, color: '#6b7280', border: '1px solid #2d3748', padding: '1px 4px', borderRadius: 3 }}>
              OWASP {rule.owaspRef}
            </span>
          )}
          {rule.cweRef && (
            <span style={{ fontSize: 9, color: '#6b7280', border: '1px solid #2d3748', padding: '1px 4px', borderRadius: 3 }}>
              {rule.cweRef}
            </span>
          )}
        </div>
      )}
    </div>
  )
}

/** Panneau gauche — inspection HTTP (requête + réponse) */
function HttpPanel({ data }: { data: JourneyData }) {
  const { request, response } = data

  return (
    <div style={{
      background: '#0d1f30', border: '1px solid #1f3a56', borderRadius: 8,
      padding: '14px 16px', overflowY: 'auto', height: '100%',
      fontSize: 12, boxSizing: 'border-box',
    }}>
      <PanelSection title="Requête HTTP">
        <Row label="Méthode" value={<code style={{ color: '#06b6d4' }}>{request.method}</code>} />
        <Row label="URI" value={request.uri} />

        {request.originalPath && request.normalizedPath &&
          request.originalPath !== request.normalizedPath && (
          <>
            <Row
              label="Chemin brut (WAF)"
              value={<code style={{ color: '#fbbf24' }}>{request.originalPath}</code>}
            />
            <Row
              label="Transformation théorique"
              value={<code style={{ color: '#94a3b8' }}>{request.normalizedPath}</code>}
            />
            <div style={{
              fontSize: 9, color: '#fbbf24', background: '#1a1200',
              border: '1px solid #fbbf2430', borderRadius: 4, padding: '5px 8px',
              marginBottom: 8, lineHeight: 1.5,
            }}>
              ⚠ Écart de normalisation — WAF-NORM-001
            </div>
          </>
        )}

        {request.headers && Object.keys(request.headers).length > 0 && (
          <div style={{ marginTop: 6 }}>
            <div style={{ color: '#6b7280', fontSize: 9, marginBottom: 4 }}>En-têtes</div>
            <MonoBlock>
              {Object.entries(request.headers).map(([k, v]) => (
                <div key={k}><span style={{ color: '#67e8f9' }}>{k}</span>: {v}</div>
              ))}
            </MonoBlock>
          </div>
        )}

        {request.bodyExcerpt && (
          <div style={{ marginTop: 6 }}>
            <div style={{ color: '#6b7280', fontSize: 9, marginBottom: 4 }}>Corps</div>
            <MonoBlock>{request.bodyExcerpt}</MonoBlock>
          </div>
        )}
      </PanelSection>

      <PanelSection title="Réponse HTTP">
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
        {response.latencyMs != null && (
          <Row label="Latence totale" value={`${response.latencyMs} ms`} />
        )}
        {response.headers && (
          <div style={{ marginTop: 6 }}>
            <div style={{ color: '#6b7280', fontSize: 9, marginBottom: 4 }}>En-têtes de réponse</div>
            <MonoBlock>
              {Object.entries(response.headers).map(([k, v]) => (
                <div key={k}><span style={{ color: '#67e8f9' }}>{k}</span>: {v}</div>
              ))}
            </MonoBlock>
          </div>
        )}
        {response.bodyExcerpt && (
          <div style={{ marginTop: 6 }}>
            <div style={{ color: '#6b7280', fontSize: 9, marginBottom: 4 }}>Corps (extrait)</div>
            <MonoBlock>{response.bodyExcerpt}</MonoBlock>
          </div>
        )}
        {response.source === 'unknown' && (
          <div style={{
            fontSize: 9, color: '#8b98a9', background: '#0f1117',
            border: '1px solid #2d3748', borderRadius: 4, padding: '5px 8px', marginTop: 6, lineHeight: 1.5,
          }}>
            Un code HTTP 403 ne prouve pas que le WAF a bloqué. Un signal explicite est requis.
          </div>
        )}
      </PanelSection>
    </div>
  )
}

/** Panneau droit — analyse WAF (décision, règles, télémétrie) */
function WafPanel({ data }: { data: JourneyData }) {
  const { waf, target } = data
  const stateColor = STATE_COLORS[waf.decision]

  return (
    <div style={{
      background: '#0d1f30', border: '1px solid #1f3a56', borderRadius: 8,
      padding: '14px 16px', overflowY: 'auto', height: '100%',
      fontSize: 12, boxSizing: 'border-box',
    }}>
      <PanelSection title={`Analyse WAF — ${waf.engine}${waf.version ? ` v${waf.version}` : ''}`}>
        <Row
          label="Décision"
          value={
            <span style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
              <span style={{ color: stateColor, fontWeight: 700 }}>{STATE_LABELS[waf.decision]}</span>
              <ConfidencePill level={waf.decisionConfidence} />
            </span>
          }
        />
        {waf.decisionReason && <Row label="Motif" value={waf.decisionReason} />}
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
        {waf.processingTimeMs != null && (
          <Row label="Temps traitement WAF" value={`${waf.processingTimeMs} ms`} />
        )}
      </PanelSection>

      <PanelSection title="Règles déclenchées">
        {waf.rulesTriggered.length > 0 ? (
          waf.rulesTriggered.map(rule => <RuleRow key={rule.id} rule={rule} />)
        ) : (
          <div style={{ color: '#6b7280', fontSize: 10, fontStyle: 'italic' }}>
            {waf.decision === 'unknown' ? 'Déclenchement des règles inconnu.' : 'Aucune règle relevée dans cette simulation.'}
          </div>
        )}
      </PanelSection>

      <PanelSection title="Cible">
        <Row label="URL" value={target.url} />
        <Row
          label="Réception"
          value={
            target.reached == null
              ? <UnknownIndicator label="Non confirmée" />
              : target.reached
              ? <span style={{ color: '#22c55e' }}>Atteinte</span>
              : <span style={{ color: '#ef4444' }}>Non atteinte</span>
          }
        />
        <Row label="Confiance" value={<ConfidencePill level={target.reachedConfidence} />} />
        {target.processingTimeMs != null && (
          <Row label="Temps traitement cible" value={`${target.processingTimeMs} ms`} />
        )}
      </PanelSection>

      <PanelSection title="Sources de télémétrie">
        <Row label="Décision WAF" value={<ConfidencePill level={waf.decisionConfidence} />} />
        <Row label="Réception cible" value={<ConfidencePill level={target.reachedConfidence} />} />
        <div style={{ color: '#6b7280', fontSize: 9, marginTop: 6, lineHeight: 1.6 }}>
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
        subtitle="Inspection détaillée du trajet requête → WAF → cible. Données simulées à titre pédagogique."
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
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <div className="flex flex-wrap gap-1.5">
            {STATES.map(s => {
              const active = state === s.value
              const c = STATE_COLORS[s.value]
              return (
                <button
                  key={s.value}
                  aria-pressed={active}
                  onClick={() => { setState(s.value); setSelectedNode(null) }}
                  style={{
                    padding: '5px 10px', borderRadius: 5, fontSize: 12, fontWeight: 600,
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
            className="text-xs text-[var(--color-text-secondary)]"
            data-testid="simulated-badge"
          >
            Données simulées
          </span>
        </div>
        {/* Graphe — hauteur fixe, scroll horizontal si écran étroit */}
        <div className="overflow-x-auto" style={{ flexShrink: 0 }}>
          <div style={{ height: 290, minWidth: 560 }}>
            <RequestJourney
              data={data}
              selectedNode={selectedNode}
              onSelectNode={setSelectedNode}
            />
          </div>
        </div>

        {/* 2 panneaux — remplissent l'espace restant. L'outline suit le nœud sélectionné. */}
        <div className="flex-1 min-h-0 grid gap-3 md:grid-cols-2">
          <div
            style={{
              borderRadius: 8,
              outline: selectedNode === 'runner' ? '2px solid #60a5fa' : undefined,
              outlineOffset: 2,
            }}
          >
            <HttpPanel data={data} />
          </div>
          <div
            style={{
              borderRadius: 8,
              outline: (selectedNode === 'waf' || selectedNode === 'target') ? '2px solid #60a5fa' : undefined,
              outlineOffset: 2,
            }}
          >
            <WafPanel data={data} />
          </div>
        </div>
      </div>
    </main>
  )
}
