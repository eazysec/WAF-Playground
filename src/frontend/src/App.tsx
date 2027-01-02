import { lazy, Suspense, useEffect, useState } from 'react'
import { Routes, Route, useLocation, Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Sidebar } from '@/components/app/Sidebar'
import { ScrollToTop } from '@/components/app/ScrollToTop'
import Dashboard     from '@/routes/Dashboard'
import WafEngines    from '@/routes/WafEngines'
import Scenarios     from '@/routes/Scenarios'
import Campaigns     from '@/routes/Campaigns'
import LiveMonitor   from '@/routes/LiveMonitor'
import Events        from '@/routes/Events'
import Investigation from '@/routes/Investigation'
import Benchmark     from '@/routes/Benchmark'
import RuleLab       from '@/routes/RuleLab'
import Learning      from '@/routes/Learning'
import Help          from '@/routes/Help'
import Reports       from '@/routes/Reports'
import Adapters      from '@/routes/Adapters'
import Settings      from '@/routes/Settings'
import Checkpoints   from '@/routes/Checkpoints'

const InvestigationStudio = lazy(() => import('@/routes/InvestigationStudio'))
const WorkshopInstructions = lazy(() => import('@/routes/WorkshopInstructions'))

// Correspondance route → clé i18n de titre d'onglet
const ROUTE_TITLES: Array<{ pattern: RegExp | string; labelKey: string }> = [
  { pattern: /^\/investigation\/studio/i, labelKey: 'studio.title' },
  { pattern: '/engines',       labelKey: 'nav.waf_engines' },
  { pattern: '/scenarios',     labelKey: 'nav.scenarios' },
  { pattern: '/campaigns',     labelKey: 'nav.campaigns' },
  { pattern: '/monitor',       labelKey: 'nav.live_monitor' },
  { pattern: '/events',        labelKey: 'nav.events' },
  { pattern: '/investigation', labelKey: 'nav.investigation' },
  { pattern: '/benchmark',     labelKey: 'nav.benchmark' },
  { pattern: '/rule-lab',      labelKey: 'nav.rule_lab' },
  { pattern: '/learning',      labelKey: 'nav.learning' },
  { pattern: '/help',          labelKey: 'nav.help' },
  { pattern: '/reports',       labelKey: 'nav.reports' },
  { pattern: '/adapters',      labelKey: 'nav.adapters' },
  { pattern: '/checkpoints',   labelKey: 'nav.checkpoints' },
  { pattern: '/settings',      labelKey: 'nav.settings' },
  { pattern: '/',              labelKey: 'nav.dashboard' },
]

function useTitleSync() {
  const { t } = useTranslation('ui')
  const { pathname } = useLocation()
  useEffect(() => {
    const match = ROUTE_TITLES.find(({ pattern }) =>
      typeof pattern === 'string'
        ? pathname === pattern || pathname.startsWith(pattern + '/')
        : pattern.test(pathname),
    )
    const label = match ? t(match.labelKey) : t('page.not_found', { defaultValue: 'Page introuvable' })
    document.title = `${label} — WAF Playground`
  }, [pathname, t])
}

/** Page 404 — URL inconnue */
function NotFound() {
  const { t } = useTranslation('ui')
  return (
    <main className="flex-1 p-6 space-y-4" data-testid="not-found">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('page.not_found', { defaultValue: 'Page introuvable' })}
      </h1>
      <p className="text-sm text-[var(--color-text-secondary)]">
        {t('page.not_found_desc', {
          defaultValue: "Cette adresse ne correspond à aucune page de WAF Playground.",
        })}
      </p>
      <Link
        to="/"
        className="inline-block rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-2 text-sm text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
        data-testid="not-found-home-link"
      >
        {t('nav.dashboard')}
      </Link>
    </main>
  )
}

export default function App() {
  const [collapsed, setCollapsed] = useState(false)
  const { pathname } = useLocation()

  useTitleSync()

  if (pathname.toLowerCase().replace(/\/+$/, '') === '/investigation/studio') {
    return <Suspense fallback={<p role="status">Cyber Investigation Studio…</p>}><InvestigationStudio /></Suspense>
  }

  if (/^\/learning\/[^/]+\/instructions$/i.test(pathname)) {
    return <Suspense fallback={<p role="status">{pathname}</p>}><WorkshopInstructions /></Suspense>
  }

  return (
    <div className="flex min-h-svh bg-[var(--color-bg-primary)]">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(c => !c)} />
      {/* Décalage synchronisé avec la largeur sidebar (240 px / 56 px) */}
      <div className={`flex-1 min-w-0 overflow-x-hidden flex flex-col motion-safe:transition-[padding] duration-200 ${collapsed ? 'pl-14' : 'pl-60'}`}>
        <ScrollToTop />
        <Routes>
          <Route path="/"             element={<Dashboard />} />
          <Route path="/engines"      element={<WafEngines />} />
          <Route path="/scenarios"    element={<Scenarios />} />
          <Route path="/campaigns"    element={<Campaigns />} />
          <Route path="/monitor"      element={<LiveMonitor />} />
          <Route path="/events"       element={<Events />} />
          <Route path="/investigation" element={<Investigation />} />
          <Route path="/benchmark"    element={<Benchmark />} />
          <Route path="/rule-lab"     element={<RuleLab />} />
          <Route path="/learning"     element={<Learning />} />
          <Route path="/help"         element={<Help />} />
          <Route path="/reports"      element={<Reports />} />
          <Route path="/adapters"     element={<Adapters />} />
          <Route path="/settings"     element={<Settings />} />
          <Route path="/checkpoints"  element={<Checkpoints />} />
          <Route path="*"             element={<NotFound />} />
        </Routes>
      </div>
    </div>
  )
}
