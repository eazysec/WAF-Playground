import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { SeverityBadge } from '@/components/app/SeverityBadge'

describe('SeverityBadge', () => {
  it('affiche le label du niveau', () => {
    render(<SeverityBadge level="critical" />)
    expect(screen.getByText('Critique')).toBeDefined()
  })

  it('affiche tous les niveaux sans erreur', () => {
    const levels = ['critical', 'high', 'medium', 'low', 'info', 'ok', 'unknown', 'blocked'] as const
    for (const level of levels) {
      const { unmount } = render(<SeverityBadge level={level} />)
      unmount()
    }
  })

  it('a un aria-label accessible', () => {
    render(<SeverityBadge level="high" />)
    const badge = screen.getByRole('status')
    expect(badge.getAttribute('aria-label')).toBe('Sévérité haute')
  })
})
