// src/frontend/src/components/app/Panel.tsx
// Carte avec fond dégradé, bordure et coins arrondis — remplace les div ad hoc dans les routes.

import type { ReactNode } from 'react'

interface PanelProps {
  title?: string
  action?: ReactNode
  children: ReactNode
  className?: string
}

export function Panel({ title, action, children, className = '' }: PanelProps) {
  return (
    <section
      className={`min-w-0 rounded-lg border border-[var(--color-border)] overflow-hidden ${className}`}
      style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
    >
      {(title || action) && (
        <div
          className="flex items-center justify-between gap-3 px-4 py-3 border-b border-[var(--color-border)]"
          style={{ background: 'linear-gradient(90deg, var(--color-bg-elevated), var(--color-bg-surface))' }}
        >
          {title && (
            <h2 className="text-xs font-semibold uppercase tracking-widest text-[var(--color-text-secondary)]">
              {title}
            </h2>
          )}
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  )
}
