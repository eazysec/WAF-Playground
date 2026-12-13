import {
  AlertCircle,
  AlertTriangle,
  AlertOctagon,
  Info,
  CheckCircle,
  HelpCircle,
  Ban,
  type LucideIcon,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { SEVERITY_CONFIG, type SeverityLevel } from '@/lib/severity'

const SEVERITY_ICONS: Record<SeverityLevel, LucideIcon> = {
  critical: AlertOctagon,
  high:     AlertCircle,
  medium:   AlertTriangle,
  low:      Info,
  info:     Info,
  ok:       CheckCircle,
  unknown:  HelpCircle,
  blocked:  Ban,
}

interface SeverityBadgeProps {
  level: SeverityLevel
  className?: string
  /** Afficher uniquement l'icône (texte masqué visuellement mais présent pour lecteurs d'écran) */
  iconOnly?: boolean
}

/**
 * SeverityBadge — badge texte + pictogramme pour chaque niveau de sévérité.
 * Jamais couleur seule : toujours texte + icône (WCAG AA).
 */
export function SeverityBadge({ level, className, iconOnly = false }: SeverityBadgeProps) {
  const config = SEVERITY_CONFIG[level]
  const Icon = SEVERITY_ICONS[level]

  return (
    <span
      role="status"
      aria-label={config.ariaLabel}
      className={cn(
        'inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium',
        config.colorClass,
        config.bgClass,
        config.borderClass,
        className,
      )}
    >
      <Icon size={12} aria-hidden="true" />
      {iconOnly ? (
        <span className="sr-only">{config.label}</span>
      ) : (
        <span>{config.label}</span>
      )}
    </span>
  )
}
