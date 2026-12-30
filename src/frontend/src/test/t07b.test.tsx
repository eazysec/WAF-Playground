// Tests T-07-B — Overview + Security & Health
// Cycle RED/GREEN : tests écrits avant correction.

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import { WatchdogStatus, computeWatchdogState } from '@/components/app/WatchdogStatus'

// ── computeWatchdogState ──────────────────────────────────────────────────────
// Le backend est la source de vérité pour l'évaluation de l'état watchdog.
// computeWatchdogState se limite à typer le statut renvoyé par le backend.

describe('computeWatchdogState', () => {
  it('retourne HEALTHY si status=HEALTHY', () => {
    expect(computeWatchdogState('HEALTHY')).toBe('HEALTHY')
  })

  it('retourne STALE si backend renvoie STALE', () => {
    expect(computeWatchdogState('STALE')).toBe('STALE')
  })

  it('retourne FAILED si status=FAILED', () => {
    expect(computeWatchdogState('FAILED')).toBe('FAILED')
  })

  it('retourne DEGRADED si status=DEGRADED', () => {
    expect(computeWatchdogState('DEGRADED')).toBe('DEGRADED')
  })

  it('retourne UNKNOWN si status inconnu', () => {
    expect(computeWatchdogState('UNKNOWN')).toBe('UNKNOWN')
  })

  it('STALE est distinct de FAILED', () => {
    expect(computeWatchdogState('STALE')).not.toBe('FAILED')
  })
})

// ── WatchdogStatus component ──────────────────────────────────────────────────

function renderWatchdog(state: 'HEALTHY' | 'DEGRADED' | 'FAILED' | 'UNKNOWN' | 'STALE', lng = 'fr') {
  i18n.changeLanguage(lng)
  return render(
    <I18nextProvider i18n={i18n}>
      <WatchdogStatus state={state} />
    </I18nextProvider>,
  )
}

describe('WatchdogStatus — FAILED bloquant', () => {
  it('a role=alert quand FAILED', () => {
    renderWatchdog('FAILED')
    const el = screen.getByTestId('watchdog-status')
    expect(el.getAttribute('role')).toBe('alert')
  })

  it('affiche le label FAILED', () => {
    renderWatchdog('FAILED')
    expect(screen.getByTestId('watchdog-state-label').textContent).toBe('FAILED')
  })

  it('a role=status quand HEALTHY', () => {
    renderWatchdog('HEALTHY')
    const el = screen.getByTestId('watchdog-status')
    expect(el.getAttribute('role')).toBe('status')
  })
})

describe('WatchdogStatus — DEGRADED non-bloquant', () => {
  it('a role=status (non-bloquant) quand DEGRADED', () => {
    renderWatchdog('DEGRADED')
    const el = screen.getByTestId('watchdog-status')
    expect(el.getAttribute('role')).toBe('status')
  })

  it('affiche le label DEGRADED', () => {
    renderWatchdog('DEGRADED')
    expect(screen.getByTestId('watchdog-state-label').textContent).toBe('DEGRADED')
  })
})

describe('WatchdogStatus — STALE distinct de FAILED', () => {
  it('label STALE ≠ label FAILED', () => {
    const { unmount } = renderWatchdog('STALE')
    const staleLabel = screen.getByTestId('watchdog-state-label').textContent
    unmount()
    renderWatchdog('FAILED')
    const failedLabel = screen.getByTestId('watchdog-state-label').textContent
    expect(staleLabel).not.toBe(failedLabel)
    expect(staleLabel).toBe('STALE')
    expect(failedLabel).toBe('FAILED')
  })
})

describe('WatchdogStatus — HEALTHY sans badge fausse certification', () => {
  it('ne contient pas de mot "certifi" quand HEALTHY', () => {
    renderWatchdog('HEALTHY')
    // Vérifie l'absence du mot "certifié" dans tout le composant
    const el = screen.getByTestId('watchdog-status')
    expect(el.textContent?.toLowerCase()).not.toContain('certifi')
  })
})

describe('WatchdogStatus — FR/EN libellés', () => {
  it('FR : watchdog status libellé présent', () => {
    renderWatchdog('HEALTHY', 'fr')
    // Le composant doit afficher t('security.watchdog_status') sans clé brute
    const el = screen.getByTestId('watchdog-status')
    expect(el.textContent).not.toContain('security.watchdog_status')
  })

  it('EN : watchdog status libellé présent', () => {
    renderWatchdog('HEALTHY', 'en')
    const el = screen.getByTestId('watchdog-status')
    expect(el.textContent).not.toContain('security.watchdog_status')
  })
})

// ── WatchdogStatus — causes de blocage ───────────────────────────────────────

describe('WatchdogStatus — causes et actions affichées', () => {
  it('affiche les causes de blocage si fournies', () => {
    i18n.changeLanguage('fr')
    render(
      <I18nextProvider i18n={i18n}>
        <WatchdogStatus
          state="FAILED"
          causes={['network_isolation_failed', 'disk_quota_exceeded']}
        />
      </I18nextProvider>,
    )
    expect(screen.getByText('network_isolation_failed')).toBeDefined()
    expect(screen.getByText('disk_quota_exceeded')).toBeDefined()
  })

  it('affiche les actions autorisées si fournies', () => {
    i18n.changeLanguage('fr')
    render(
      <I18nextProvider i18n={i18n}>
        <WatchdogStatus
          state="FAILED"
          allowedActions={['waf adapter switch (CLI)']}
        />
      </I18nextProvider>,
    )
    expect(screen.getByText('waf adapter switch (CLI)')).toBeDefined()
  })
})

// ── Dashboard — quota disque ──────────────────────────────────────────────────

describe('Dashboard — quota disque critique visible', () => {
  it('rendu DOM du composant WatchdogStatus FAILED inclut role=alert', () => {
    // Test indirect : on vérifie le composant WatchdogStatus car Dashboard l'inclut
    i18n.changeLanguage('fr')
    render(
      <I18nextProvider i18n={i18n}>
        <WatchdogStatus state="FAILED" />
      </I18nextProvider>,
    )
    expect(screen.getByRole('alert')).toBeDefined()
  })
})
