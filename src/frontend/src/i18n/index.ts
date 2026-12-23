// src/frontend/src/i18n/index.ts — Infrastructure i18n (D-43, T-07-A)
// react-i18next + i18next, namespaces : ui | domains | errors
// Persistance : localStorage key "waf-lang"
// FR par défaut ; détection clés manquantes activée en mode développement.

import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import frUi from './locales/fr/ui.json'
import frDomains from './locales/fr/domains.json'
import frErrors from './locales/fr/errors.json'
import enUi from './locales/en/ui.json'
import enDomains from './locales/en/domains.json'
import enErrors from './locales/en/errors.json'

const storedLang = typeof localStorage !== 'undefined'
  ? (localStorage.getItem('waf-lang') ?? 'fr')
  : 'fr'

i18n
  .use(initReactI18next)
  .init({
    lng: storedLang,
    fallbackLng: 'fr',
    ns: ['ui', 'domains', 'errors'],
    defaultNS: 'ui',
    resources: {
      fr: { ui: frUi, domains: frDomains, errors: frErrors },
      en: { ui: enUi, domains: enDomains, errors: enErrors },
    },
    interpolation: {
      escapeValue: false, // React échappe déjà par défaut
    },
    // Clés manquantes loguées en développement uniquement
    saveMissing: import.meta.env.DEV,
    missingKeyHandler: import.meta.env.DEV
      ? (_lngs, _ns, key) => console.warn('[i18n] clé manquante:', key)
      : undefined,
  })

// Synchroniser l'attribut lang du document avec la langue active (D-43).
// Appliqué au démarrage et à chaque changement de langue.
function syncDocLang(lang: string) {
  if (typeof document !== 'undefined') {
    document.documentElement.lang = lang
  }
}

syncDocLang(storedLang)
i18n.on('languageChanged', syncDocLang)

export default i18n
