import { lazy, Suspense, useState } from 'react'
import { Routes, Route, useLocation } from 'react-router-dom'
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
import Reports       from '@/routes/Reports'
import Adapters      from '@/routes/Adapters'
import Settings      from '@/routes/Settings'
import Checkpoints   from '@/routes/Checkpoints'

const InvestigationStudio = lazy(() => import('@/routes/InvestigationStudio'))

export default function App() {
  const [collapsed, setCollapsed] = useState(false)
  const { pathname } = useLocation()

  if (pathname.toLowerCase().replace(/\/+$/, '') === '/investigation/studio') {
    return <Suspense fallback={<p role="status">Cyber Investigation Studio…</p>}><InvestigationStudio /></Suspense>
  }

  return (
    <div className="flex min-h-svh bg-[var(--color-bg-primary)]">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(c => !c)} />
      {/* Décalage synchronisé avec la largeur sidebar (240 px / 56 px) */}
      <div className={`flex-1 motion-safe:transition-[padding] duration-200 ${collapsed ? 'pl-14' : 'pl-60'}`}>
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
          <Route path="/reports"      element={<Reports />} />
          <Route path="/adapters"     element={<Adapters />} />
          <Route path="/settings"     element={<Settings />} />
          <Route path="/checkpoints"  element={<Checkpoints />} />
        </Routes>
      </div>
    </div>
  )
}
