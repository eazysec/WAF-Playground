// src/frontend/src/routes/Events.tsx — Événements (V1)
// En V1, les événements sont consultables depuis Surveillance en direct (/monitor)
// et Investigation (/investigation). Un journal centralisé des événements est prévu
// hors périmètre V1.

import { Link } from 'react-router-dom'
import { Activity, Search } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/components/app/PageHeader'
import { GridLayout } from '@/components/app/GridLayout'

export default function Events() {
  const { t } = useTranslation('ui')

  return (
    <main className="flex-1 flex flex-col min-h-0">
      <PageHeader
        title={t('nav.events')}
        subtitle={t('events.page_subtitle', {
          defaultValue: 'Les événements réseau et WAF sont accessibles depuis Surveillance et Investigation.',
        })}
      />

      <div className="p-6 space-y-5" data-testid="events-v1-notice">
        <GridLayout cols="two">
          <Link
            to="/monitor"
            data-testid="events-monitor-link"
            className="flex items-start gap-4 rounded-lg border border-[var(--color-border)] p-5 transition-colors hover:border-[var(--color-accent)]/60 hover:bg-[var(--color-bg-elevated)]"
            style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
          >
            <div className="mt-0.5 shrink-0 rounded-md bg-[var(--color-bg-elevated)] p-2">
              <Activity size={20} className="text-[var(--color-accent)]" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="font-medium text-[var(--color-text-primary)]">{t('nav.live_monitor')}</p>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                {t('events.monitor_desc', {
                  defaultValue: "Suivi en temps réel d'un run actif : événements, métriques, statut.",
                })}
              </p>
            </div>
          </Link>

          <Link
            to="/investigation"
            data-testid="events-investigation-link"
            className="flex items-start gap-4 rounded-lg border border-[var(--color-border)] p-5 transition-colors hover:border-[var(--color-accent)]/60 hover:bg-[var(--color-bg-elevated)]"
            style={{ background: 'linear-gradient(145deg, var(--color-bg-surface), var(--color-bg-primary) 90%)' }}
          >
            <div className="mt-0.5 shrink-0 rounded-md bg-[var(--color-bg-elevated)] p-2">
              <Search size={20} className="text-[var(--color-accent)]" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="font-medium text-[var(--color-text-primary)]">{t('nav.investigation')}</p>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                {t('events.investigation_desc', {
                  defaultValue: "Analyse détaillée d'une requête : décision WAF, règles, télémétrie.",
                })}
              </p>
            </div>
          </Link>
        </GridLayout>

        <p className="text-xs text-[var(--color-text-secondary)]">
          {t('events.future_notice', {
            defaultValue:
              "Un journal centralisé consultable par filtre (type, sévérité, date) est prévu dans une version ultérieure.",
          })}
        </p>
      </div>
    </main>
  )
}
