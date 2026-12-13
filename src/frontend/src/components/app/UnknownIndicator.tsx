import { HelpCircle } from 'lucide-react'
import { cn } from '@/lib/utils'

interface UnknownIndicatorProps {
  /** Libellé à afficher — défaut : "Inconnu" */
  label?: string
  className?: string
}

/**
 * UnknownIndicator — affiche explicitement une valeur inconnue ou indéterminée.
 * Ne JAMAIS masquer une valeur inconnue (OBSERVABILITY.md, UX-004).
 */
export function UnknownIndicator({ label = 'Inconnu', className }: UnknownIndicatorProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 text-[var(--color-text-disabled)] text-xs',
        className,
      )}
      aria-label={`Valeur inconnue : ${label}`}
    >
      <HelpCircle size={12} aria-hidden="true" />
      <span>{label}</span>
    </span>
  )
}
