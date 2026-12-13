import { cn } from '@/lib/utils'

interface SkeletonProps {
  className?: string
}

function Skeleton({ className }: SkeletonProps) {
  return (
    <div
      className={cn(
        'animate-pulse rounded-md bg-[var(--color-bg-elevated)]',
        className,
      )}
      aria-hidden="true"
    />
  )
}

interface LoadingStateProps {
  /** Nombre de lignes skeleton à afficher */
  lines?: number
  className?: string
}

/**
 * LoadingState — skeleton loader pour les panneaux en chargement.
 * aria-busy communique l'état aux lecteurs d'écran.
 */
export function LoadingState({ lines = 3, className }: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Chargement en cours"
      className={cn('flex flex-col gap-3', className)}
    >
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton
          key={i}
          className={cn('h-4', i === 0 ? 'w-3/4' : i === lines - 1 ? 'w-1/2' : 'w-full')}
        />
      ))}
      <span className="sr-only">Chargement en cours…</span>
    </div>
  )
}
