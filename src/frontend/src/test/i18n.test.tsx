// Tests T-07-A — Infrastructure i18n : FR/EN, clés présentes, persistance
// Cycle RED/GREEN : tests écrits avant l'implémentation.

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'

// Composant de test minimal : affiche une clé via useTranslation
import { useTranslation } from 'react-i18next'

function TestComponent({ langKey }: { langKey: string }) {
  const { t } = useTranslation('ui')
  return <span data-testid="label">{t(langKey)}</span>
}

function renderWithI18n(lng: string, langKey: string) {
  i18n.changeLanguage(lng)
  return render(
    <I18nextProvider i18n={i18n}>
      <TestComponent langKey={langKey} />
    </I18nextProvider>,
  )
}

describe('i18n — clés de navigation présentes', () => {
  const navKeys = [
    'nav.dashboard',
    'nav.waf_engines',
    'nav.scenarios',
    'nav.campaigns',
    'nav.live_monitor',
    'nav.investigation',
    'nav.benchmark',
    'nav.learning',
    'nav.reports',
    'nav.adapters',
    'nav.settings',
  ]

  it.each(navKeys)('FR : clé "%s" résolue (non brute)', async (key) => {
    renderWithI18n('fr', key)
    const label = screen.getByTestId('label')
    // La valeur ne doit pas être la clé brute
    expect(label.textContent).not.toBe(key)
    expect(label.textContent!.length).toBeGreaterThan(0)
  })

  it.each(navKeys)('EN : clé "%s" résolue (non brute)', async (key) => {
    renderWithI18n('en', key)
    const label = screen.getByTestId('label')
    expect(label.textContent).not.toBe(key)
    expect(label.textContent!.length).toBeGreaterThan(0)
  })
})

describe('i18n — libellés FR corrects', () => {
  beforeEach(() => { i18n.changeLanguage('fr') })

  it('nav.dashboard → "Tableau de bord"', () => {
    renderWithI18n('fr', 'nav.dashboard')
    expect(screen.getByTestId('label').textContent).toBe('Tableau de bord')
  })

  it('nav.campaigns → "Campagnes"', () => {
    renderWithI18n('fr', 'nav.campaigns')
    expect(screen.getByTestId('label').textContent).toBe('Campagnes')
  })

  it('nav.investigation → "Investigation"', () => {
    renderWithI18n('fr', 'nav.investigation')
    expect(screen.getByTestId('label').textContent).toBe('Investigation')
  })

  it('common.loading → "Chargement…"', () => {
    renderWithI18n('fr', 'common.loading')
    expect(screen.getByTestId('label').textContent).toBe('Chargement…')
  })
})

describe('i18n — libellés EN corrects', () => {
  beforeEach(() => { i18n.changeLanguage('en') })

  it('nav.dashboard → "Dashboard"', () => {
    renderWithI18n('en', 'nav.dashboard')
    expect(screen.getByTestId('label').textContent).toBe('Dashboard')
  })

  it('nav.campaigns → "Campaigns"', () => {
    renderWithI18n('en', 'nav.campaigns')
    expect(screen.getByTestId('label').textContent).toBe('Campaigns')
  })

  it('nav.investigation → "Investigation"', () => {
    renderWithI18n('en', 'nav.investigation')
    expect(screen.getByTestId('label').textContent).toBe('Investigation')
  })

  it('common.loading → "Loading…"', () => {
    renderWithI18n('en', 'common.loading')
    expect(screen.getByTestId('label').textContent).toBe('Loading…')
  })
})

describe('i18n — namespaces domains et errors présents', () => {
  it('FR : domains.waf.status_healthy résolu', () => {
    i18n.changeLanguage('fr')
    expect(i18n.t('waf.status_healthy', { ns: 'domains' })).toBe('Sain')
  })

  it('EN : domains.waf.status_healthy résolu', () => {
    i18n.changeLanguage('en')
    expect(i18n.t('waf.status_healthy', { ns: 'domains' })).toBe('Healthy')
  })

  it('FR : errors.backend_unavailable résolu', () => {
    i18n.changeLanguage('fr')
    const val = i18n.t('backend_unavailable', { ns: 'errors' })
    expect(val).not.toBe('backend_unavailable')
    expect(val.length).toBeGreaterThan(10)
  })

  it('EN : errors.backend_unavailable résolu', () => {
    i18n.changeLanguage('en')
    const val = i18n.t('backend_unavailable', { ns: 'errors' })
    expect(val).not.toBe('backend_unavailable')
    expect(val.length).toBeGreaterThan(10)
  })
})

describe('i18n — cohérence FR / EN (clés identiques)', () => {
  it('toutes les clés FR sont présentes en EN', () => {
    const frKeys = Object.keys((i18n.getResourceBundle('fr', 'ui') as Record<string, unknown>) ?? {})
    const enKeys = Object.keys((i18n.getResourceBundle('en', 'ui') as Record<string, unknown>) ?? {})
    expect(frKeys.sort()).toEqual(enKeys.sort())
  })

  it('toutes les clés FR domains sont présentes en EN', () => {
    const frKeys = Object.keys((i18n.getResourceBundle('fr', 'domains') as Record<string, unknown>) ?? {})
    const enKeys = Object.keys((i18n.getResourceBundle('en', 'domains') as Record<string, unknown>) ?? {})
    expect(frKeys.sort()).toEqual(enKeys.sort())
  })

  it('toutes les clés FR errors sont présentes en EN', () => {
    const frKeys = Object.keys((i18n.getResourceBundle('fr', 'errors') as Record<string, unknown>) ?? {})
    const enKeys = Object.keys((i18n.getResourceBundle('en', 'errors') as Record<string, unknown>) ?? {})
    expect(frKeys.sort()).toEqual(enKeys.sort())
  })
})
