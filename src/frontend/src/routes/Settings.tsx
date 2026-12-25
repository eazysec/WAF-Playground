// src/frontend/src/routes/Settings.tsx — Paramètres (D-43)
// Sélecteur de langue FR/EN. Persistance via localStorage ("waf-lang").
// Le sélecteur de langue est accessible au clavier et annoncé par les technologies d'assistance.
// Toute autre fonctionnalité de paramétrage reste hors périmètre V1.

import { useTranslation } from 'react-i18next'
import i18n from '@/i18n/index'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'

const LANGUAGES = [
  { code: 'fr', labelKey: 'settings.language_fr' },
  { code: 'en', labelKey: 'settings.language_en' },
] as const

export default function Settings() {
  const { t, i18n: i18nCtx } = useTranslation('ui')
  const currentLang = i18nCtx.language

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

        <Panel title={t('settings.coming_soon_title', { defaultValue: 'À venir' })}>
          <p className="text-sm text-[var(--color-text-secondary)]">
            {t('settings.coming_soon_desc', {
              defaultValue: 'D\'autres préférences (thème, notifications) seront disponibles dans une version ultérieure.',
            })}
          </p>
        </Panel>
      </div>
    </main>
  )
}
