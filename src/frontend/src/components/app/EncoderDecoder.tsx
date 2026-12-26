import { useState, useCallback } from 'react'
import { useTranslation } from 'react-i18next'

// ─── Opérations ───────────────────────────────────────────────────────────────

type OpId =
  | 'url-encode'
  | 'url-decode'
  | 'html-entities-encode'
  | 'base64-encode'
  | 'base64-decode'
  | 'hex-encode'
  | 'unicode-escape'

interface Step {
  op: OpId
}

function applyOp(op: OpId, input: string): string {
  switch (op) {
    case 'url-encode':
      return encodeURIComponent(input)
    case 'url-decode':
      try { return decodeURIComponent(input) } catch { return input }
    case 'html-entities-encode':
      return input
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
    case 'base64-encode':
      try { return btoa(unescape(encodeURIComponent(input))) } catch { return input }
    case 'base64-decode':
      try { return decodeURIComponent(escape(atob(input))) } catch { return input }
    case 'hex-encode':
      return Array.from(input)
        .map(c => '%' + c.charCodeAt(0).toString(16).toUpperCase().padStart(2, '0'))
        .join('')
    case 'unicode-escape':
      return Array.from(input)
        .map(c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'))
        .join('')
    default:
      return input
  }
}

function computeOutput(input: string, steps: Step[]): string {
  return steps.reduce((acc, step) => applyOp(step.op, acc), input)
}

// ─── Composant ────────────────────────────────────────────────────────────────

interface EncoderDecoderProps {
  onSendToPlayground: (value: string, target: 'body' | 'path') => void
}

const OP_IDS: OpId[] = [
  'url-encode',
  'url-decode',
  'html-entities-encode',
  'base64-encode',
  'base64-decode',
  'hex-encode',
  'unicode-escape',
]

export function EncoderDecoder({ onSendToPlayground }: EncoderDecoderProps) {
  const { t } = useTranslation('ui')
  const [input, setInput] = useState('')
  const [steps, setSteps] = useState<Step[]>([{ op: 'url-encode' }])
  const [copied, setCopied] = useState(false)

  const output = computeOutput(input, steps)

  const addStep = useCallback(() => {
    setSteps(s => [...s, { op: 'url-encode' }])
  }, [])

  const removeStep = useCallback((i: number) => {
    setSteps(s => s.filter((_, j) => j !== i))
  }, [])

  const setStepOp = useCallback((i: number, op: OpId) => {
    setSteps(s => s.map((step, j) => j === i ? { ...step, op } : step))
  }, [])

  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(output)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch { /* ignore */ }
  }, [output])

  const opLabel = (op: OpId) => t(`encoder.op_${op.replace(/-/g, '_')}` as never, { defaultValue: op })

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-4" data-testid="encoder-decoder">
      {/* Input */}
      <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-2">
        <label className="block text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
          {t('encoder.input_label')}
        </label>
        <textarea
          value={input}
          onChange={e => setInput(e.target.value)}
          rows={4}
          className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs font-mono text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)] resize-y"
          placeholder="Entrez le texte à transformer…"
          data-testid="encoder-input"
        />
      </div>

      {/* Steps */}
      <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-2">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
            Transformations
          </span>
          <button
            type="button"
            onClick={addStep}
            className="text-xs text-[var(--color-accent)] hover:underline"
            data-testid="encoder-add-step"
          >
            {t('encoder.add_step')}
          </button>
        </div>
        {steps.length === 0 ? (
          <p className="text-xs text-[var(--color-text-secondary)] italic">
            Aucune transformation. Ajoutez-en une pour commencer.
          </p>
        ) : (
          steps.map((step, i) => (
            <div key={i} className="flex items-center gap-2">
              <span className="text-xs text-[var(--color-text-secondary)] w-5 text-right shrink-0">
                {i + 1}.
              </span>
              <select
                value={step.op}
                onChange={e => setStepOp(i, e.target.value as OpId)}
                className="flex-1 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-2 py-1 text-xs text-[var(--color-text-primary)] focus:outline-none focus:border-[var(--color-accent)]"
                data-testid={`encoder-step-op-${i}`}
              >
                {OP_IDS.map(op => (
                  <option key={op} value={op}>{opLabel(op)}</option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => removeStep(i)}
                className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-sev-critical)] px-1"
                aria-label="Supprimer cette transformation"
                data-testid={`encoder-remove-step-${i}`}
              >
                ✕
              </button>
            </div>
          ))
        )}
      </div>

      {/* Output */}
      <div className="rounded-lg border border-[var(--color-border)] bg-panel-surface p-4 space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-[var(--color-text-secondary)] uppercase tracking-wide">
            {t('encoder.output_label')}
          </span>
          <button
            type="button"
            onClick={handleCopy}
            className="text-xs text-[var(--color-accent)] hover:underline"
            data-testid="encoder-copy"
          >
            {copied ? '✓ Copié' : t('encoder.copy')}
          </button>
        </div>
        <div
          className="w-full rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs font-mono text-[var(--color-text-primary)] min-h-[64px] break-all whitespace-pre-wrap"
          data-testid="encoder-output"
        >
          {output || <span className="text-[var(--color-text-secondary)] italic">Le résultat apparaîtra ici.</span>}
        </div>

        {/* Boutons envoyer */}
        <div className="flex items-center gap-2 pt-1">
          <button
            type="button"
            onClick={() => onSendToPlayground(output, 'body')}
            disabled={!output}
            className="rounded-md border border-[var(--color-accent)] px-3 py-1.5 text-xs font-medium text-[var(--color-accent)] hover:bg-[var(--color-bg-elevated)] disabled:opacity-40 disabled:cursor-not-allowed"
            data-testid="encoder-send-body"
          >
            {t('encoder.send_to_playground_body')}
          </button>
          <button
            type="button"
            onClick={() => onSendToPlayground(output, 'path')}
            disabled={!output}
            className="rounded-md border border-[var(--color-border)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)] disabled:opacity-40 disabled:cursor-not-allowed"
            data-testid="encoder-send-path"
          >
            {t('encoder.send_to_playground_path')}
          </button>
        </div>
      </div>
    </div>
  )
}
