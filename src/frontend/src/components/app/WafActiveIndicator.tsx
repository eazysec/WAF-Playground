// src/frontend/src/components/app/WafActiveIndicator.tsx — Indicateur moteur WAF (F76)
//
// Composant compact destiné à Playground / Fuzzer / Rule Lab.
// Affiche le moteur actif, son badge d'état, et un lien vers la page Moteur WAF.
// Polling passif (10s) ; aucune logique de bascule ici (centralisée dans /adapters).

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Server, Loader2 } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { usePolling } from '@/hooks/usePolling'
import { IS_SIMULATED } from '@/lib/dataProvider'
import { simulatedAdapters } from '@/fixtures/index'

// ── Types ─────────────────────────────────────────────────────────────────────

interface Adapter {
  id: string
  name: string
  adapterType: string
  version?: string
  isActive?: boolean
  switchRequested?: boolean
  switchEngaged?: boolean
  switchFailed?: boolean
}

interface AdapterListResponse {
  items: Adapter[]
  total: number
}

// ── Composant ─────────────────────────────────────────────────────────────────

export function WafActiveIndicator() {
  const { t } = useTranslation('ui')
  const [liveData, setLiveData] = useState<AdapterListResponse | null>(null)

  usePolling<AdapterListResponse>({
    url: '/api/adapters',
    isRunning: false,
    enabled: !IS_SIMULATED,
    onData: setLiveData,
  })

  const simulatedData: AdapterListResponse = {
    items: [
      {
        ...simulatedAdapters.active,
        adapterType: 'modsecurity-crs',
        isActive: true,
        switchRequested: false,
        switchEngaged: false,
        switchFailed: false,
      },
    ],
    total: 1,
  }

  const dataState = useData<AdapterListResponse>('/api/adapters', simulatedData)

  const data = IS_SIMULATED
    ? (dataState.status === 'ok' ? dataState.data : null)
    : liveData

  const active = data?.items.find(a => a.isActive) ?? data?.items[0] ?? null

  if (!active) return null

  return (
    <Link
      to="/adapters"
      className="inline-flex items-center gap-2 rounded-md border border-[var(--color-border)] px-2.5 py-1.5 text-xs text-[var(--color-text-secondary)] hover:border-[var(--color-accent)] hover:text-[var(--color-text-primary)] transition-colors"
      title={t('adapters.page_title')}
    >
      {active.switchEngaged ? (
        <Loader2 size={12} className="animate-spin text-yellow-400 shrink-0" />
      ) : (
        <Server size={12} className="shrink-0" aria-hidden="true" />
      )}
      <span>{active.name}</span>
      {active.version && (
        <span className="text-[var(--color-text-secondary)]">v{active.version}</span>
      )}
      <StateBadge adapter={active} t={t} />
    </Link>
  )
}

// ── Badge état ────────────────────────────────────────────────────────────────

function StateBadge({
  adapter,
  t,
}: {
  adapter: Adapter
  t: (key: string) => string
}) {
  if (adapter.switchFailed) {
    return <span className="rounded-full border border-red-700/60 px-1.5 text-red-400">{t('adapters.status_failed')}</span>
  }
  if (adapter.switchEngaged) {
    return <span className="rounded-full border border-yellow-700/60 px-1.5 text-yellow-400">{t('adapters.status_engaging')}</span>
  }
  if (adapter.switchRequested) {
    return <span className="rounded-full border border-blue-700/60 px-1.5 text-blue-400">{t('adapters.status_requested')}</span>
  }
  if (adapter.isActive) {
    return <span className="rounded-full border border-green-700/60 px-1.5 text-green-400">{t('adapters.status_active')}</span>
  }
  return null
}
