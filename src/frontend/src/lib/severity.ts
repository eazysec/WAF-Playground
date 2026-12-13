/**
 * Niveaux de sévérité du WAF Playground.
 * Jamais couleur seule : toujours texte + pictogramme (WCAG AA).
 */
export type SeverityLevel =
  | 'critical'
  | 'high'
  | 'medium'
  | 'low'
  | 'info'
  | 'ok'
  | 'unknown'
  | 'blocked'

export interface SeverityConfig {
  label: string
  colorClass: string        // classe Tailwind pour la couleur de texte
  bgClass: string           // classe Tailwind pour le fond
  borderClass: string       // classe Tailwind pour la bordure
  ariaLabel: string
}

export const SEVERITY_CONFIG: Record<SeverityLevel, SeverityConfig> = {
  critical: {
    label: 'Critique',
    colorClass: 'text-[var(--color-sev-critical)]',
    bgClass: 'bg-red-950/40',
    borderClass: 'border-[var(--color-sev-critical)]/30',
    ariaLabel: 'Sévérité critique',
  },
  high: {
    label: 'Haute',
    colorClass: 'text-[var(--color-sev-high)]',
    bgClass: 'bg-orange-950/40',
    borderClass: 'border-[var(--color-sev-high)]/30',
    ariaLabel: 'Sévérité haute',
  },
  medium: {
    label: 'Moyenne',
    colorClass: 'text-[var(--color-sev-medium)]',
    bgClass: 'bg-yellow-950/40',
    borderClass: 'border-[var(--color-sev-medium)]/30',
    ariaLabel: 'Sévérité moyenne',
  },
  low: {
    label: 'Basse',
    colorClass: 'text-[var(--color-sev-low)]',
    bgClass: 'bg-blue-950/40',
    borderClass: 'border-[var(--color-sev-low)]/30',
    ariaLabel: 'Sévérité basse',
  },
  info: {
    label: 'Info',
    colorClass: 'text-[var(--color-sev-info)]',
    bgClass: 'bg-gray-800/40',
    borderClass: 'border-[var(--color-sev-info)]/30',
    ariaLabel: 'Information',
  },
  ok: {
    label: 'OK',
    colorClass: 'text-[var(--color-sev-ok)]',
    bgClass: 'bg-green-950/40',
    borderClass: 'border-[var(--color-sev-ok)]/30',
    ariaLabel: 'Statut OK',
  },
  unknown: {
    label: 'Inconnu',
    colorClass: 'text-[var(--color-sev-unknown)]',
    bgClass: 'bg-gray-800/40',
    borderClass: 'border-[var(--color-sev-unknown)]/30',
    ariaLabel: 'Statut inconnu',
  },
  blocked: {
    label: 'Bloqué',
    colorClass: 'text-[var(--color-sev-blocked)]',
    bgClass: 'bg-purple-950/40',
    borderClass: 'border-[var(--color-sev-blocked)]/30',
    ariaLabel: 'Bloqué',
  },
}
