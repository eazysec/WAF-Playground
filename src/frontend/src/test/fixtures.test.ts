// Tests T-07-A — Fixtures mode simulated : _simulated présent, structure valide
import { describe, it, expect } from 'vitest'
import {
  simulatedHealth,
  simulatedAdapters,
  simulatedScenarios,
  simulatedCampaigns,
  simulatedMetrics,
  simulatedEvents,
  simulatedCheckpoints,
  simulatedWorkshops,
} from '@/fixtures/index'

const ALL_FIXTURES = [
  simulatedHealth,
  simulatedAdapters,
  simulatedScenarios,
  simulatedCampaigns,
  simulatedMetrics,
  simulatedEvents,
  simulatedCheckpoints,
  simulatedWorkshops,
]

describe('fixtures — marqueur _simulated présent', () => {
  it.each(ALL_FIXTURES.map((f, i) => [i, f]))('fixture %i porte _simulated: true', (_i, fixture) => {
    expect((fixture as Record<string, unknown>)._simulated).toBe(true)
  })
})

describe('fixtures — structures clés', () => {
  it('simulatedHealth contient watchdog et isolation', () => {
    expect(simulatedHealth).toHaveProperty('watchdog.status')
    expect(simulatedHealth).toHaveProperty('isolation.status')
  })

  it('simulatedAdapters contient active.id et available', () => {
    expect(simulatedAdapters.active).toHaveProperty('id')
    expect(Array.isArray(simulatedAdapters.available)).toBe(true)
  })

  it('simulatedScenarios contient au moins 1 scénario validé D-32', () => {
    const validated = simulatedScenarios.items.filter(s => s.validated)
    expect(validated.length).toBeGreaterThanOrEqual(1)
  })

  it('simulatedScenarios contient un scénario ambiguous hors matrices', () => {
    const ambiguous = simulatedScenarios.items.find(s => s.classification === 'ambiguous')
    expect(ambiguous).toBeDefined()
  })

  it('simulatedCampaigns contient au moins 1 run COMPLETED', () => {
    const hasCompleted = simulatedCampaigns.items.some(c =>
      c.runs.some(r => r.status === 'COMPLETED'),
    )
    expect(hasCompleted).toBe(true)
  })

  it('simulatedMetrics : recall_det et fpr_det présents', () => {
    expect(simulatedMetrics.detection).toHaveProperty('recall.value')
    expect(simulatedMetrics.detection).toHaveProperty('fpr.value')
  })

  it('simulatedMetrics : latences bloquées/passantes/erreur séparées', () => {
    expect(simulatedMetrics.latencies).toHaveProperty('blocked')
    expect(simulatedMetrics.latencies).toHaveProperty('passing')
    expect(simulatedMetrics.latencies).toHaveProperty('error')
  })

  it('simulatedEvents : events ordonnés par timestamp', () => {
    const events = [...simulatedEvents.events]
    const sorted = [...events].sort((a, b) =>
      new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime(),
    )
    expect(events.map(e => e.id)).toEqual(sorted.map(e => e.id))
  })

  it('simulatedCheckpoints : factory et instructor présents, sans boutons de suppression dans la structure', () => {
    const factory = simulatedCheckpoints.items.find(c => c.role === 'factory')
    const instructor = simulatedCheckpoints.items.find(c => c.role === 'instructor')
    expect(factory).toBeDefined()
    expect(instructor).toBeDefined()
    // Les boutons de suppression sont absents (D-38) — vérifiable au niveau UI
  })

  it('simulatedWorkshops : atelier PLANNED sans bouton démarrer possible', () => {
    const planned = simulatedWorkshops.items.find(w => w.status === 'PLANNED')
    expect(planned).toBeDefined()
    // Le statut PLANNED déclenche l'absence du bouton Démarrer — vérifiable au niveau UI
  })
})

describe('fixtures — no raw_data', () => {
  it('aucune fixture ne contient de champ raw_data', () => {
    for (const fixture of ALL_FIXTURES) {
      const json = JSON.stringify(fixture)
      expect(json).not.toContain('"raw_data"')
    }
  })
})
