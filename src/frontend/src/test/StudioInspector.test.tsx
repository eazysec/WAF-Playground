import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { StudioInspector } from '@/components/studio/StudioInspector'
import { projectJourney, studioCases, type StudioCase } from '@/lib/studioJourney'

describe('Studio inspector', () => {
  it('renders HTTP bodies as inert text and redacts sensitive headers in the DOM', () => {
    const excerpt = '<strong>Extrait HTTP</strong>'
    const trace: StudioCase = { ...studioCases.allowed, response: {
      ...studioCases.allowed.response,
      headers: [['Authorization', 'secret-de-fixture'], ['Content-Type', 'text/plain']],
      excerpt,
    } }
    const { container } = render(<StudioInspector trace={trace} projection={projectJourney(trace, null)}
      current={null} locale="fr" tab="response" setTab={vi.fn()} standalone={false}/>)
    expect(screen.getByText(excerpt).tagName).toBe('PRE')
    expect(container.querySelector('pre strong')).toBeNull()
    expect(screen.getByText('•••')).toBeDefined()
    expect(screen.queryByText('secret-de-fixture')).toBeNull()
  })
})
