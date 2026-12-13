import { useState } from 'react'
import { UnknownIndicator } from './UnknownIndicator'
import {
  type JourneyData,
  type JourneyRule,
  CONFIDENCE_LABELS,
  STATE_LABELS,
  STATE_COLORS,
} from '@/lib/journey'

// ─── Section repliable ────────────────────────────────────────────────────────

function Section({
  title, children, defaultOpen = true,
}: { title: string; children: React.ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <section>
      <button
        onClick={() => setOpen(o => !o)}
        aria-expanded={open}
        style={{
          width: '100%', display: 'flex', justifyContent: 'space-between',
          alignItems: 'center', background: 'none', border: 'none', cursor: 'pointer',
          padding: '0 0 7px 0', borderBottom: '1px solid #1e2535', marginBottom: open ? 10 : 0,
        }}
      >
        <span style={{
          fontSize: 10, fontWeight: 700, letterSpacing: '0.08em',
          textTransform: 'uppercase', color: '#8b98a9',
        }}>
          {title}
        </span>
        <span aria-hidden="true" style={{ color: '#4b5563', fontSize: 12, lineHeight: 1 }}>
          {open ? '▲' : '▼'}
        </span>
      </button>
      {open && <div>{children}</div>}
    </section>
  )
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div style={{ display: 'flex', gap: 8, marginBottom: 7, alignItems: 'flex-start' }}>
      <span style={{ color: '#8b98a9', fontSize: 11, minWidth: 130, flexShrink: 0 }}>{label}</span>
      <span style={{ color: '#cdd6e0', fontSize: 11, fontFamily: 'monospace', wordBreak: 'break-all' }}>
        {value ?? <UnknownIndicator />}
      </span>
    </div>
  )
}

function ConfidencePill({ level }: { level: 'confirmed' | 'inferred' | 'unknown' }) {
  const colors = { confirmed: '#22c55e', inferred: '#eab308', unknown: '#6b7280' }
  const c = colors[level]
  return (
    <span style={{
      fontSize: 9, fontWeight: 700, padding: '2px 6px', borderRadius: 99,
      border: `1px solid ${c}40`, color: c, background: `${c}12`,
      letterSpacing: '0.06em', textTransform: 'uppercase',
    }}>
      {CONFIDENCE_LABELS[level]}
    </span>
  )
}

function MonoBlock({ children }: { children: React.ReactNode }) {
  return (
    <div style={{
      background: '#0a0d13', border: '1px solid #2d3748', borderRadius: 6,
      padding: '8px 10px', fontFamily: 'monospace', fontSize: 10,
      color: '#cdd6e0', lineHeight: 1.6, wordBreak: 'break-all',
    }}>
      {children}
    </div>
  )
}

function RuleCard({ rule }: { rule: JourneyRule }) {
  return (
    <div style={{
      background: '#0f1117', border: '1px solid #2d3748',
      borderRadius: 6, padding: '8px 10px', marginBottom: 6,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
        <code style={{ color: '#06b6d4', fontSize: 11, fontWeight: 700 }}>{rule.id}</code>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {rule.score != null && (
            <span style={{ color: '#cdd6e0', fontSize: 10 }}>Score : <strong>{rule.score}</strong></span>
          )}
          {rule.phase != null && (
            <span style={{ color: '#6b7280', fontSize: 10 }}>Phase {rule.phase}</span>
          )}
        </div>
      </div>
      {rule.description && (
        <p style={{ color: '#94a3b8', fontSize: 11, margin: '0 0 5px 0', lineHeight: 1.5 }}>
          {rule.description}
        </p>
      )}
      {rule.evidence && (
        <code style={{
          display: 'block', fontSize: 10, color: '#fca5a5',
          background: '#1a0808', border: '1px solid #ef444430',
          padding: '3px 7px', borderRadius: 4, marginTop: 4, wordBreak: 'break-all',
        }}>
          {rule.evidence}
        </code>
      )}
      {(rule.owaspRef || rule.cweRef) && (
        <div style={{ display: 'flex', gap: 6, marginTop: 7 }}>
          {rule.owaspRef && (
            <span style={{
              fontSize: 9, color: '#8b98a9', border: '1px solid #2d3748',
              padding: '1px 5px', borderRadius: 3, background: '#1a1f2e',
            }}>
              OWASP {rule.owaspRef}
            </span>
          )}
          {rule.cweRef && (
            <span style={{
              fontSize: 9, color: '#8b98a9', border: '1px solid #2d3748',
              padding: '1px 5px', borderRadius: 3, background: '#1a1f2e',
            }}>
              {rule.cweRef}
            </span>
          )}
        </div>
      )}
    </div>
  )
}

// ─── Composant principal ──────────────────────────────────────────────────────

interface InvestigationPanelProps {
  data: JourneyData
  selectedNode?: 'runner' | 'waf' | 'target' | 'response' | null
}

export function InvestigationPanel({ data, selectedNode }: InvestigationPanelProps) {
  const { request, waf, target, response } = data
  const stateColor = STATE_COLORS[waf.decision]
  const show = (kind: string) => !selectedNode || selectedNode === kind

  return (
    <div
      aria-label="Panneau d'investigation"
      style={{
        background: '#1a1f2e', border: '1px solid #2d3748', borderRadius: 10,
        padding: '14px 16px', display: 'flex', flexDirection: 'column', gap: 18,
        overflowY: 'auto', height: '100%', fontSize: 12, color: '#e2e8f0',
        boxSizing: 'border-box',
      }}
    >
      {/* En-tête */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
        <div style={{ minWidth: 0 }}>
          <div style={{ color: '#6b7280', fontSize: 10, marginBottom: 4 }}>
            {request.id ? `Requête #${request.id}` : 'ID inconnu'}
            {request.campaignId ? ` · Campagne ${request.campaignId}` : ''}
          </div>
          <div style={{ display: 'flex', gap: 7, alignItems: 'center', flexWrap: 'wrap' }}>
            <code style={{ color: '#06b6d4', fontWeight: 700, fontSize: 12 }}>{request.method}</code>
            <code style={{ color: '#cdd6e0', wordBreak: 'break-all', fontSize: 11 }}>{request.uri}</code>
          </div>
        </div>
        <span style={{
          fontSize: 11, fontWeight: 700, padding: '3px 10px', borderRadius: 99,
          border: `1px solid ${stateColor}40`, color: stateColor,
          background: `${stateColor}18`, whiteSpace: 'nowrap', flexShrink: 0,
        }}>
          {STATE_LABELS[waf.decision]}
        </span>
      </div>

      {/* Requête HTTP */}
      {show('runner') && (
        <Section title="Requête HTTP">
          <Row label="Méthode" value={request.method} />
          <Row label="URI" value={request.uri} />
          {request.originalPath && request.normalizedPath &&
            request.originalPath !== request.normalizedPath && (
            <>
              <Row
                label="Chemin brut (WAF)"
                value={<code style={{ color: '#fbbf24' }}>{request.originalPath}</code>}
              />
              <Row
                label="Chemin normalisé"
                value={<code style={{ color: '#94a3b8' }}>{request.normalizedPath}</code>}
              />
              <div style={{
                fontSize: 10, color: '#fbbf24', background: '#1a1200',
                border: '1px solid #fbbf2430', borderRadius: 5, padding: '6px 9px', marginBottom: 8,
                lineHeight: 1.5,
              }}>
                ⚠ Écart de normalisation — le WAF a inspecté le chemin brut, le backend a normalisé.
              </div>
            </>
          )}
          {request.headers && Object.keys(request.headers).length > 0 && (
            <>
              <div style={{ color: '#8b98a9', fontSize: 10, marginBottom: 5, marginTop: 4 }}>En-têtes</div>
              <MonoBlock>
                {Object.entries(request.headers).map(([k, v]) => (
                  <div key={k}><span style={{ color: '#67e8f9' }}>{k}</span>: {v}</div>
                ))}
              </MonoBlock>
            </>
          )}
          {request.bodyExcerpt && (
            <>
              <div style={{ color: '#8b98a9', fontSize: 10, margin: '8px 0 5px' }}>Corps (extrait)</div>
              <MonoBlock>{request.bodyExcerpt}</MonoBlock>
            </>
          )}
        </Section>
      )}

      {/* Analyse WAF */}
      {show('waf') && (
        <Section title={`WAF — ${waf.engine}${waf.version ? ` v${waf.version}` : ''}`}>
          <Row
            label="Décision"
            value={
              <span style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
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
            <Row label="Temps traitement" value={`${waf.processingTimeMs} ms`} />
          )}

          {waf.rulesTriggered.length > 0 ? (
            <div style={{ marginTop: 10 }}>
              <div style={{ color: '#8b98a9', fontSize: 10, marginBottom: 8 }}>
                {waf.rulesTriggered.length} règle(s) déclenchée(s)
              </div>
              {waf.rulesTriggered.map(rule => <RuleCard key={rule.id} rule={rule} />)}
            </div>
          ) : (
            <div style={{ color: '#6b7280', fontSize: 11, fontStyle: 'italic', marginTop: 6 }}>
              Aucune règle déclenchée — trafic autorisé sans log.
            </div>
          )}
        </Section>
      )}

      {/* Cible */}
      {show('target') && (
        <Section title="Application cible" defaultOpen={false}>
          <Row label="URL" value={target.url} />
          <Row
            label="Réception"
            value={
              target.reached == null ? <UnknownIndicator label="Non confirmée" /> :
              target.reached ? <span style={{ color: '#22c55e' }}>Confirmée</span> :
              <span style={{ color: '#ef4444' }}>Non atteinte</span>
            }
          />
          <Row label="Confiance" value={<ConfidencePill level={target.reachedConfidence} />} />
          {target.processingTimeMs != null && (
            <Row label="Temps traitement" value={`${target.processingTimeMs} ms`} />
          )}
          {target.reached == null && (
            <div style={{
              fontSize: 10, color: '#8b98a9', background: '#0f1117',
              border: '1px solid #2d3748', borderRadius: 5, padding: '6px 9px', marginTop: 4, lineHeight: 1.5,
            }}>
              Un code HTTP 403 reçu par le runner ne prouve pas que la cible n'a pas été atteinte.
              Un signal WAF explicite est requis pour confirmer le blocage.
            </div>
          )}
        </Section>
      )}

      {/* Réponse */}
      {show('response') && (
        <Section title="Réponse HTTP" defaultOpen={false}>
          <Row
            label="Code HTTP"
            value={response.statusCode != null
              ? <strong style={{ fontSize: 13 }}>{response.statusCode}</strong>
              : <UnknownIndicator />}
          />
          <Row
            label="Source"
            value={
              <span style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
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
          {response.headers && Object.keys(response.headers).length > 0 && (
            <>
              <div style={{ color: '#8b98a9', fontSize: 10, margin: '6px 0 5px' }}>En-têtes de réponse</div>
              <MonoBlock>
                {Object.entries(response.headers).map(([k, v]) => (
                  <div key={k}><span style={{ color: '#67e8f9' }}>{k}</span>: {v}</div>
                ))}
              </MonoBlock>
            </>
          )}
          {response.bodyExcerpt && (
            <>
              <div style={{ color: '#8b98a9', fontSize: 10, margin: '6px 0 5px' }}>Corps (extrait)</div>
              <MonoBlock>{response.bodyExcerpt}</MonoBlock>
            </>
          )}
        </Section>
      )}

      {/* Télémétrie */}
      {!selectedNode && (
        <Section title="Sources de télémétrie" defaultOpen={false}>
          <Row label="Décision WAF" value={<ConfidencePill level={waf.decisionConfidence} />} />
          <Row label="Réception cible" value={<ConfidencePill level={target.reachedConfidence} />} />
          <Row label="Source réponse" value={<ConfidencePill level={response.sourceConfidence} />} />
          <div style={{ color: '#6b7280', fontSize: 10, marginTop: 8, lineHeight: 1.6 }}>
            <strong style={{ color: '#8b98a9' }}>Inféré</strong> : déduit du code HTTP ou du log partiel,
            sans signal WAF explicite. <strong style={{ color: '#8b98a9' }}>Confirmé</strong> : signal
            direct du moteur (log, en-tête, réponse signée).
          </div>
        </Section>
      )}
    </div>
  )
}
