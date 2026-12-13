import { describe, expect, it } from 'vitest'
import { studioCases, projectJourney, safeHttpHeaders, safeExcerpt } from '@/lib/studioJourney'

describe('Studio D5 evidence and replay', () => {
  it('keeps an observed 403 separate from an unknown decision, detection and response origin', () => {
    const trace = studioCases.unknown
    expect(trace.response.status).toBe(403)
    expect(trace.response.source.value).toBe('unknown')
    expect(trace.detection).toBe('unknown')
    expect(trace.decision.value).toBe('unknown')
    expect(projectJourney(trace, null).returnFrom).toBeNull()
    expect(projectJourney(trace, null).forward).toBe('unknown')
  })

  it('counts contributions but excludes threshold evaluation', () => {
    const trace = studioCases.blocked
    expect(trace.rules.filter(rule => rule.role === 'contribution').map(rule => [rule.id, rule.points])).toEqual([['930130', 5]])
    expect(trace.rules.find(rule => rule.id === '949110')).toMatchObject({ role: 'evaluation' })
    expect(trace.rules.reduce((sum, rule) => sum + (rule.role === 'contribution' ? rule.points : 0), 0)).toBe(trace.score?.total)
    expect(studioCases.detected.score).toMatchObject({ total: 5, threshold: 5 })
    expect(studioCases.detected.decision.value).toBe('pass')
  })

  it('distinguishes all blocking positions from target receipt and response origin', () => {
    expect(projectJourney(studioCases.blocked, null)).toMatchObject({ forward: 'not-executed', returnFrom: 'waf' })
    expect(projectJourney(studioCases.afterForward, null)).toMatchObject({ forward: 'traversed', returnFrom: 'waf' })
    expect(studioCases.afterForward.target.receipt.value).toBe('unknown')
    expect(projectJourney(studioCases.onResponse, null)).toMatchObject({ forward: 'traversed', upstreamResponse: 'traversed', returnFrom: 'waf' })
    expect(studioCases.onResponse.target.receipt.value).toBe('reached')
    expect(projectJourney(studioCases.phaseUnknown, null)).toMatchObject({ forward: 'unknown', returnFrom: null })
  })

  it('shows only evidence available at a replay step', () => {
    const trace = studioCases.blocked
    expect(projectJourney(trace, 'sent')).toMatchObject({ ingress: 'future', forward: 'future', status: null, decision: null })
    expect(projectJourney(trace, 'decide')).toMatchObject({ forward: 'not-executed', status: null, decision: 'block' })
    expect(projectJourney(trace, 'received')).toMatchObject({ forward: 'not-executed', status: 403, returnFrom: 'waf' })
    expect(studioCases.blocked.events.some(event => event.id === 'target-receipt')).toBe(false)
  })

  it('retains the evidence grade of theoretical and observed transformations', () => {
    expect(studioCases.blocked.transformations[0]?.evidence.grade).toBe('theoretical')
    expect(studioCases.detected.transformations[0]?.evidence.grade).toBe('observed')
    expect(studioCases.unknown.transformations).toEqual([])
  })

  it('bounds displayed content, redacts sensitive headers and preserves inert text', () => {
    expect(safeHttpHeaders([['Authorization', 'secret'], ['Set-Cookie', 'secret'], ['Accept', 'text/plain'], ['Invalid name', 'secret']])).toEqual([
      ['Authorization', '•••'], ['Set-Cookie', '•••'], ['Accept', 'text/plain'],
    ])
    expect(safeExcerpt('<strong>Texte</strong>')).toBe('<strong>Texte</strong>')
    expect(safeExcerpt('a'.repeat(2200)).length).toBeLessThanOrEqual(2048)
    expect(safeExcerpt('a\u202Eb')).toBe('a�b')
  })

  it('keeps every event dependency earlier than its effect', () => {
    for (const trace of Object.values(studioCases)) {
      expect(new Set(trace.events.map(event => event.id)).size).toBe(trace.events.length)
      trace.events.forEach((event, index) => {
        for (const predecessor of event.causedBy) {
          expect(trace.events.slice(0, index).some(candidate => candidate.id === predecessor)).toBe(true)
        }
      })
    }
  })
})
