import { TrendingUp, TrendingDown, Minus } from 'lucide-react'
import { cn } from '@/lib/utils'
import { UnknownIndicator } from './UnknownIndicator'

interface MetricCardProps {
  label: string
  value: string | number | null | undefined
  unit?: string
  denominator?: string | number
  trend?: 'up' | 'down' | 'stable' | null
  trendLabel?: string
  className?: string
}

/**
 * MetricCard — carte de métrique avec valeur, label, dénominateur et tendance.
 * Si la valeur est null/undefined : affiche UnknownIndicator (jamais masqué).
 * Dénominateur toujours visible si fourni (OBSERVABILITY.md).
 */
export function MetricCard({
  label,
  value,
  unit,
  denominator,
  trend,
  trendLabel,
  className,
}: MetricCardProps) {
  const TrendIcon = trend === 'up' ? TrendingUp : trend === 'down' ? TrendingDown : Minus
  const trendColor =
    trend === 'up' ? 'text-[var(--color-sev-ok)]' :
    trend === 'down' ? 'text-[var(--color-sev-critical)]' :
    'text-[var(--color-text-disabled)]'

  return (
    <div
      className={cn(
        'rounded-lg border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4',
        className,
      )}
    >
      <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-secondary)]">
        {label}
      </p>

      <div className="mt-2 flex items-baseline gap-1">
        {value == null ? (
          <UnknownIndicator />
        ) : (
          <>
            <span className="text-2xl font-semibold text-[var(--color-text-primary)]">
              {value}
            </span>
            {unit && (
              <span className="text-sm text-[var(--color-text-secondary)]">{unit}</span>
            )}
          </>
        )}
      </div>

      {denominator != null && (
        <p className="mt-1 text-xs text-[var(--color-text-disabled)]">
          sur {denominator}
        </p>
      )}

      {trend != null && (
        <div className={cn('mt-2 flex items-center gap-1 text-xs', trendColor)}>
          <TrendIcon size={12} aria-hidden="true" />
          {trendLabel && <span>{trendLabel}</span>}
        </div>
      )}
    </div>
  )
}
