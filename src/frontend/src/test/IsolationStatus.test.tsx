import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { IsolationStatus } from '@/components/app/IsolationStatus'

describe('IsolationStatus', () => {
  it('affiche PASS sans bannière bloquante', () => {
    render(<IsolationStatus state="pass" />)
    expect(screen.getByText('Isolation : PASS')).toBeDefined()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('affiche FAIL avec role=alert', () => {
    render(<IsolationStatus state="fail" />)
    expect(screen.getByRole('alert')).toBeDefined()
  })

  it('affiche INDÉTERMINÉ avec role=alert', () => {
    render(<IsolationStatus state="indeterminate" />)
    expect(screen.getByRole('alert')).toBeDefined()
    expect(screen.getByText(/INDÉTERMINÉ/)).toBeDefined()
  })
})
