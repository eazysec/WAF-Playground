/** Composant badge verdict WAF — partagé entre Playground, Fuzzer, Librairie.
 *
 * Utilise data-verdict + CSS piloté par tokens (index.css).
 * Aucun mapping couleur dans ce fichier.
 */

const VALID_VERDICTS = new Set(['blocked', 'allowed', 'detected', 'unknown'])

const VERDICT_LABELS: Record<string, string> = {
  blocked:  'Bloqué',
  allowed:  'Autorisé',
  detected: 'Détecté',
  unknown:  'Inconnu',
}

interface VerdictBadgeProps {
  verdict: string | null | undefined
  /** Remplace le label affiché si fourni. Par défaut : label traduit ou clé brute. */
  label?: string
}

export function VerdictBadge({ verdict, label }: VerdictBadgeProps) {
  const v = verdict ?? 'unknown'
  const dataVerdict = VALID_VERDICTS.has(v) ? v : 'unknown'
  return (
    <span className="inv-verdict-badge" data-verdict={dataVerdict}>
      {label ?? VERDICT_LABELS[v] ?? v}
    </span>
  )
}
