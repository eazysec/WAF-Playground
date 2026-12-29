// src/frontend/src/routes/Settings.tsx — Paramètres (D-43)
// Sélecteur de langue FR/EN. Persistance via localStorage ("waf-lang").
// Le sélecteur de langue est accessible au clavier et annoncé par les technologies d'assistance.
// Toute autre fonctionnalité de paramétrage reste hors périmètre V1.

import { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import i18n from '@/i18n/index'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { apiFetch, IS_SIMULATED } from '@/lib/dataProvider'

const LANGUAGES = [
  { code: 'fr', labelKey: 'settings.language_fr' },
  { code: 'en', labelKey: 'settings.language_en' },
] as const

interface TargetInfo {
  id: string; name: string; default_path: string
  enabled: boolean; activated: boolean
  last_observation: { ts: string; run_status: string } | null
}

export default function Settings() {
  const { t, i18n: i18nCtx } = useTranslation('ui')
  const currentLang = i18nCtx.language

  const [targets, setTargets] = useState<TargetInfo[]>([])
  const [targetsError, setTargetsError] = useState<string | null>(null)

  useEffect(() => {
    if (IS_SIMULATED) return
    apiFetch<{ targets: TargetInfo[] }>('/api/playground/targets?scope=all')
      .then((data: { targets: TargetInfo[] }) => setTargets(data.targets))
      .catch((err: unknown) => setTargetsError(err instanceof Error ? err.message : 'Erreur inconnue'))
  }, [])

  function handleLangChange(lang: string) {
    i18n.changeLanguage(lang)
    localStorage.setItem('waf-lang', lang)
    document.documentElement.lang = lang
  }

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title={t('settings.title')}
        subtitle={t('settings.subtitle', { defaultValue: 'Préférences de l\'interface WAF Playground.' })}
      />

      <div className="p-6 space-y-5 max-w-lg">
        <Panel title={t('settings.language')}>
          <fieldset aria-label={t('settings.language')}>
            <legend className="sr-only">{t('settings.language')}</legend>
            <div className="flex gap-3">
              {LANGUAGES.map(({ code, labelKey }) => {
                const isActive = currentLang === code
                return (
                  <label
                    key={code}
                    className={[
                      'flex cursor-pointer items-center gap-2 rounded-md border px-4 py-2.5 text-sm transition-colors',
                      isActive
                        ? 'border-[var(--color-accent)] bg-[var(--color-bg-elevated)] text-[var(--color-accent)] font-medium'
                        : 'border-[var(--color-border)] text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)] hover:text-[var(--color-text-primary)]',
                    ].join(' ')}
                  >
                    <input
                      type="radio"
                      name="language"
                      value={code}
                      checked={isActive}
                      onChange={() => handleLangChange(code)}
                      className="sr-only"
                      data-testid={`lang-radio-${code}`}
                    />
                    {t(labelKey)}
                  </label>
                )
              })}
            </div>
            <p className="mt-3 text-xs text-[var(--color-text-secondary)]" data-testid="lang-persisted-note">
              {t('settings.language_persisted', {
                defaultValue: 'La langue choisie est conservée entre les sessions.',
              })}
            </p>
          </fieldset>
        </Panel>

        <Panel title={t('settings.targets_title', { defaultValue: 'Applications cibles' })}>
          {IS_SIMULATED ? (
            <p className="text-sm text-[var(--color-text-secondary)]">{t('settings.targets_simulated', { defaultValue: 'Données simulées' })}</p>
          ) : targetsError ? (
            <p role="alert" className="text-xs text-red-500">{targetsError}</p>
          ) : targets.length === 0 ? (
            <p className="text-sm text-[var(--color-text-secondary)]">—</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-[var(--color-text-secondary)] border-b border-[var(--color-border)]">
                  <th className="text-left pb-2 font-medium">{t('settings.target_col_name', { defaultValue: 'Cible' })}</th>
                  <th className="text-left pb-2 font-medium">{t('settings.target_col_status', { defaultValue: 'Statut' })}</th>
                  <th className="text-left pb-2 font-medium">{t('settings.target_last_observation', { defaultValue: 'Dernier shot' })}</th>
                </tr>
              </thead>
              <tbody>
                {targets.map(tgt => {
                  const statusLabel = !tgt.enabled
                    ? { text: t('settings.target_not_configured', { defaultValue: 'Non configurée' }), color: 'text-[var(--color-text-secondary)]' }
                    : !tgt.activated
                      ? { text: t('settings.target_inactive', { defaultValue: 'Non activée' }), color: 'text-orange-500' }
                      : { text: t('settings.target_activated', { defaultValue: 'Activée (Compose)' }), color: 'text-green-600' }
                  return (
                    <tr key={tgt.id} className="border-b border-[var(--color-border)] last:border-0">
                      <td className="py-2 pr-4 font-medium">{tgt.name}</td>
                      <td className={`py-2 pr-4 ${statusLabel.color}`}>{statusLabel.text}</td>
                      <td className="py-2 text-[var(--color-text-secondary)]">
                        {tgt.last_observation
                          ? new Date(tgt.last_observation.ts).toLocaleString()
                          : t('settings.target_no_observation', { defaultValue: 'Aucune donnée' })}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          )}
        </Panel>
      </div>
    </main>
  )
}
