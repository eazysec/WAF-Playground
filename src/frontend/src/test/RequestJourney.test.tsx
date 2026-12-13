import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { RequestJourney } from '@/components/app/RequestJourney'
import type { JourneyData } from '@/lib/journey'

function makeData(state: JourneyData['waf']['decision']): JourneyData {
  return {
    request: { method: 'GET', uri: '/.%67it/config' },
    waf: {
      engine: 'ModSecurity',
      version: '3.0.12',
      rulesTriggered: [],
      decision: state,
      decisionConfidence: state === 'unknown' ? 'unknown' : 'confirmed',
    },
    target: {
      url: 'app.local:8080',
      reached: state === 'allowed' ? true : state === 'blocked' ? false : null,
      reachedConfidence: 'inferred',
    },
    response: {
      statusCode: 403,
      source: state === 'blocked' ? 'waf' : 'unknown',
      sourceConfidence: 'inferred',
    },
  }
}

describe('RequestJourney', () => {
  it('affiche la légende avec les 4 états', () => {
    render(<RequestJourney data={makeData('allowed')} />)
    // Chaque label apparaît au moins 1 fois (nœud + légende)
    expect(screen.getAllByText('Autorisé').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Détecté').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Bloqué').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Inconnu').length).toBeGreaterThan(0)
  })

  it('affiche le nom du moteur WAF', () => {
    render(<RequestJourney data={makeData('blocked')} />)
    expect(screen.getByText('ModSecurity')).toBeDefined()
  })

  it('rend sans crash pour chaque état', () => {
    const states = ['allowed', 'detected', 'blocked', 'unknown'] as const
    for (const state of states) {
      const { unmount } = render(<RequestJourney data={makeData(state)} />)
      unmount()
    }
  })
})
