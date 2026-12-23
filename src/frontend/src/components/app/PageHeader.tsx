// src/frontend/src/components/app/PageHeader.tsx
// Zone d'en-tête commune à toutes les pages standard (titre + sous-titre + action optionnelle).

import type { ReactNode } from 'react'

interface PageHeaderProps {
  title: string
  subtitle?: string
  action?: ReactNode
}

export function PageHeader({ title, subtitle, action }: PageHeaderProps) {
  return (
    <div
      className="flex items-start justify-between gap-4 border-b border-[var(--color-border)] px-6 py-5"
      style={{ background: 'linear-gradient(135deg, var(--color-bg-surface), var(--color-bg-primary) 70%)' }}
    >
      <div className="min-w-0">
        <h1 className="text-lg font-semibold tracking-tight text-[var(--color-text-primary)]">
          {title}
        </h1>
        {subtitle && (
          <p className="mt-1 text-sm text-[var(--color-text-secondary)] leading-relaxed">
            {subtitle}
          </p>
        )}
      </div>
      {action && (
        <div className="shrink-0 mt-0.5">{action}</div>
      )}
    </div>
  )
}
