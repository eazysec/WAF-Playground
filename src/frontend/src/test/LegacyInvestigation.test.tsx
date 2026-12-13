import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Investigation from '@/routes/Investigation'

describe('Investigation before the Studio preview', () => {
  it('distinguishes unknown detection from permission and avoids backend claims without proof', () => {
    render(<MemoryRouter><Investigation /></MemoryRouter>)
    fireEvent.click(screen.getByRole('button', { name: 'Inconnu' }))
    expect(screen.getByText('Déclenchement des règles inconnu.')).toBeDefined()
    expect(screen.queryByText(/trafic autorisé sans log/)).toBeNull()
    expect(screen.queryByText('Normalisé (backend)')).toBeNull()
  })

  it('includes the threshold rule without attributing another score contribution', () => {
    render(<MemoryRouter><Investigation /></MemoryRouter>)
    const evaluation = screen.getByText('rule-949110').parentElement
    expect(evaluation?.textContent).toContain('Évaluation du seuil')
    expect(evaluation?.textContent).not.toContain('Score : 5')
  })
})
