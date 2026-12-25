import { useState } from 'react'
import { UnknownIndicator } from './UnknownIndicator'
import {
  type JourneyData,
  type JourneyRule,
  CONFIDENCE_LABELS,
  STATE_LABELS,
} from '@/lib/journey'
import '../../routes/Investigation.css'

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
        className="inv-section-btn"
      >
        <span className="inv-section-btn-label">{title}</span>
        <span aria-hidden="true" className="inv-section-btn-chevron">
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
    <div className="inv-row">
      <span className="inv-row-label">{label}</span>
      <span className="inv-row-value">{value ?? <UnknownIndicator />}</span>
    </div>
  )
}

function ConfidencePill({ level }: { level: 'confirmed' | 'inferred' | 'unknown' }) {
  return (
    <span className="inv-pill" data-level={level}>
      {CONFIDENCE_LABELS[level]}
    </span>
  )
}

function MonoBlock({ children }: { children: React.ReactNode }) {
  return <div className="inv-mono">{children}</div>
}

function RuleCard({ rule }: { rule: JourneyRule }) {
  return (
    <div className="inv-rule">
      <div className="inv-rule-header">
        <code className="inv-rule-id">{rule.id}</code>
        <div className="flex gap-2 items-center">
          {rule.score != null && (
            <span className="inv-rule-meta">Score : <strong>{rule.score}</strong></span>
          )}
          {rule.phase != null && (
            <span className="inv-rule-meta">Phase {rule.phase}</span>
          )}
        </div>
      </div>
      {rule.description && (
        <p className="inv-rule-desc">{rule.description}</p>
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

// ─── Composant principal ──────────────────────────────────────────────────────

interface InvestigationPanelProps {
  data: JourneyData
  selectedNode?: 'runner' | 'waf' | 'target' | 'response' | null
}

export function InvestigationPanel({ data, selectedNode }: InvestigationPanelProps) {
  const { request, waf, target, response } = data
  const show = (kind: string) => !selectedNode || selectedNode === kind

  return (
    <div aria-label="Panneau d'investigation" className="inv-panel-side">
      {/* En-tête */}
      <div className="inv-panel-head">
        <div className="min-w-0">
          <div className="inv-panel-head-id">
            {request.id ? `Requête #${request.id}` : 'ID inconnu'}
            {request.campaignId ? ` · Campagne ${request.campaignId}` : ''}
          </div>
          <div className="inv-panel-head-row">
            <code className="inv-panel-head-method">{request.method}</code>
            <code className="inv-panel-head-uri">{request.uri}</code>
          </div>
        </div>
        <span className="inv-state-badge" data-state={waf.decision}>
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
                value={<code className="inv-code-warn">{request.originalPath}</code>}
              />
              <Row
                label="Chemin normalisé"
                value={<code className="inv-code-muted">{request.normalizedPath}</code>}
              />
              <div className="inv-norm-warning">
                ⚠ Écart de normalisation — le WAF a inspecté le chemin brut, le backend a normalisé.
              </div>
            </>
          )}
          {request.headers && Object.keys(request.headers).length > 0 && (
            <div className="inv-block-gap">
              <div className="inv-sublabel">En-têtes</div>
              <MonoBlock>
                {Object.entries(request.headers).map(([k, v]) => (
                  <div key={k}><span className="inv-mono-key">{k}</span>: {v}</div>
                ))}
              </MonoBlock>
            </div>
          )}
          {request.bodyExcerpt && (
            <div className="inv-block-gap">
              <div className="inv-sublabel">Corps (extrait)</div>
              <MonoBlock>{request.bodyExcerpt}</MonoBlock>
            </div>
          )}
        </Section>
      )}

      {/* Analyse WAF */}
      {show('waf') && (
        <Section title={`WAF — ${waf.engine}${waf.version ? ` v${waf.version}` : ''}`}>
          <Row
            label="Décision"
            value={
              <span className="flex gap-1.5 items-center">
                <span className="inv-score-state font-bold" data-state={waf.decision}>
                  {STATE_LABELS[waf.decision]}
                </span>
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
                  <strong className="inv-score-state" data-state={waf.decision}>{waf.anomalyScore}</strong>
                  {waf.anomalyThreshold != null && (
                    <span className="inv-score-muted"> / seuil {waf.anomalyThreshold}</span>
                  )}
                </span>
              }
            />
          )}
          {waf.processingTimeMs != null && (
            <Row label="Temps traitement" value={`${waf.processingTimeMs} ms`} />
          )}

          {waf.rulesTriggered.length > 0 ? (
            <div className="mt-2.5">
              <div className="inv-sublabel mb-2">
                {waf.rulesTriggered.length} règle(s) déclenchée(s)
              </div>
              {waf.rulesTriggered.map(rule => <RuleCard key={rule.id} rule={rule} />)}
            </div>
          ) : (
            <div className="inv-rule-meta-empty mt-1.5">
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
              <span className="inv-reached" data-value={String(target.reached)}>
                {target.reached ? 'Confirmée' : 'Non atteinte'}
              </span>
            }
          />
          <Row label="Confiance" value={<ConfidencePill level={target.reachedConfidence} />} />
          {target.processingTimeMs != null && (
            <Row label="Temps traitement" value={`${target.processingTimeMs} ms`} />
          )}
          {target.reached == null && (
            <div className="inv-note">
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
              ? <strong>{response.statusCode}</strong>
              : <UnknownIndicator />}
          />
          <Row
            label="Source"
            value={
              <span className="flex gap-1.5 items-center">
                {response.source === 'unknown'
                  ? <UnknownIndicator label="Non confirmée" />
                  : <span className="inv-source" data-source={response.source}>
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
            <div className="inv-block-gap">
              <div className="inv-sublabel">En-têtes de réponse</div>
              <MonoBlock>
                {Object.entries(response.headers).map(([k, v]) => (
                  <div key={k}><span className="inv-mono-key">{k}</span>: {v}</div>
                ))}
              </MonoBlock>
            </div>
          )}
          {response.bodyExcerpt && (
            <div className="inv-block-gap">
              <div className="inv-sublabel">Corps (extrait)</div>
              <MonoBlock>{response.bodyExcerpt}</MonoBlock>
            </div>
          )}
        </Section>
      )}

      {/* Télémétrie */}
      {!selectedNode && (
        <Section title="Sources de télémétrie" defaultOpen={false}>
          <Row label="Décision WAF" value={<ConfidencePill level={waf.decisionConfidence} />} />
          <Row label="Réception cible" value={<ConfidencePill level={target.reachedConfidence} />} />
          <Row label="Source réponse" value={<ConfidencePill level={response.sourceConfidence} />} />
          <div className="inv-note mt-2">
            <span className="inv-note-label">Inféré</span> : déduit du code HTTP ou du log partiel,
            sans signal WAF explicite. <span className="inv-note-label">Confirmé</span> : signal
            direct du moteur (log, en-tête, réponse signée).
          </div>
        </Section>
      )}
    </div>
  )
}
