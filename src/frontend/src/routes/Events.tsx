// src/frontend/src/routes/Events.tsx — Événements (V1)
// En V1, les événements sont consultables depuis Surveillance en direct (/monitor)
// et Investigation (/investigation). Un journal centralisé des événements est prévu
// hors périmètre V1.

import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'

export default function Events() {
  const { t } = useTranslation('ui')

  return (
    <main className="flex-1 p-6 space-y-6 max-w-2xl">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('nav.events')}
      </h1>

      <div
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-4 space-y-3 text-sm"
        data-testid="events-v1-notice"
      >
        <p className="text-[var(--color-text-secondary)]">
          {t('events.v1_notice', {
            defaultValue:
              "En V1, les événements réseau et WAF sont accessibles depuis ces 2 espaces :",
          })}
        </p>
        <ul className="space-y-2">
          <li>
            <Link
              to="/monitor"
              className="font-medium text-[var(--color-accent)] underline"
              data-testid="events-monitor-link"
            >
              {t('nav.live_monitor')}
            </Link>
            <span className="ml-2 text-[var(--color-text-secondary)]">
              {t('events.monitor_desc', {
                defaultValue: "— suivi en temps réel d'un run actif",
              })}
            </span>
          </li>
          <li>
            <Link
              to="/investigation"
              className="font-medium text-[var(--color-accent)] underline"
              data-testid="events-investigation-link"
            >
              {t('nav.investigation')}
            </Link>
            <span className="ml-2 text-[var(--color-text-secondary)]">
              {t('events.investigation_desc', {
                defaultValue: "— analyse détaillée d'une requête : décision WAF, règles, télémétrie",
              })}
            </span>
          </li>
        </ul>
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
