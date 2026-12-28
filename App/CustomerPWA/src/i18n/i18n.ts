/**
 * Own i18next instance for the CustomerPWA package.
 *
 * Package-local, not mainline's `@shared/i18n/locales` alias: `CustomerPWA`
 * is a standalone Vite package with no build-time access to that path.
 * Same key-naming convention as mainline for consistency, in case this
 * package is folded into mainline post-practicum.
 *
 * Namespace files are merged into one `translation` resource per language;
 * the `errors.*` subtree lives in `errors.<lang>.json` (the backend's
 * `check_error_code_translations.py` reads it there).
 */

import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import de from './locales/de.json'
import en from './locales/en.json'
import errorsDe from './locales/errors.de.json'
import errorsEn from './locales/errors.en.json'
import legalDe from './locales/legal.de.json'
import legalEn from './locales/legal.en.json'
import myPrizesDe from './locales/myPrizes.de.json'
import myPrizesEn from './locales/myPrizes.en.json'

const resources = {
  de: { translation: { ...de, ...errorsDe, ...legalDe, ...myPrizesDe } },
  en: { translation: { ...en, ...errorsEn, ...legalEn, ...myPrizesEn } },
}

if (!i18n.isInitialized) {
  i18n.use(initReactI18next).init({
    resources,
    lng: 'de',
    fallbackLng: 'de',
    interpolation: { escapeValue: false },
    react: { useSuspense: false },
  })
}

export default i18n
