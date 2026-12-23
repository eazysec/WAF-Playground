// src/frontend/src/routes/Settings.tsx — Paramètres (D-43)
// Sélecteur de langue FR/EN. Persistance via localStorage ("waf-lang").
// Le sélecteur de langue est accessible au clavier et annoncé par les technologies d'assistance.
// Toute autre fonctionnalité de paramétrage reste hors périmètre V1.

import { useTranslation } from 'react-i18next'
import i18n from '@/i18n/index'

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
  }

  return (
    <main className="flex-1 p-6 space-y-6 max-w-lg">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('settings.title')}
      </h1>

      <section aria-labelledby="lang-heading">
        <h2
          id="lang-heading"
          className="mb-3 text-sm font-semibold text-[var(--color-text-primary)]"
        >
          {t('settings.language')}
        </h2>

        <fieldset className="flex gap-3" aria-label={t('settings.language')}>
          <legend className="sr-only">{t('settings.language')}</legend>
          {LANGUAGES.map(({ code, labelKey }) => {
            const isActive = currentLang === code
            return (
              <label
                key={code}
                className={[
                  'flex cursor-pointer items-center gap-2 rounded-md border px-4 py-2 text-sm transition-colors',
                  isActive
                    ? 'border-[var(--color-accent)] bg-[var(--color-bg-elevated)] text-[var(--color-accent)]'
                    : 'border-[var(--color-border)] bg-[var(--color-bg-surface)] text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-elevated)]',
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
        </fieldset>

        <p className="mt-3 text-xs text-[var(--color-text-secondary)]" data-testid="lang-persisted-note">
          {t('settings.language_persisted', {
            defaultValue: 'La langue choisie est conservée entre les sessions.',
          })}
        </p>
      </section>
    </main>
  )
}
