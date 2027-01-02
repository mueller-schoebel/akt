import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import LanguageDetector from 'i18next-browser-languagedetector'

// Only the texts needed before sign-in; the rest is added by `./appTexts` (#64).
import deShared from 'virtual:locales/de/login'
import enShared from 'virtual:locales/en/login'

// Define supported languages
export const SUPPORTED_LANGUAGES = {
  de: 'Deutsch',
  en: 'English',
} as const

/**
 * Type for supported language codes.
 */
export type SupportedLanguage = keyof typeof SUPPORTED_LANGUAGES

// Resource structure for namespaces
const resources = {
  de: {
    shared: deShared,
  },
  en: {
    shared: enShared,
  },
}

const isTestEnvironment = typeof process !== 'undefined' && process.env.NODE_ENV === 'test'

// Initialize i18n with proper configuration
if (!i18n.isInitialized) {
  if (isTestEnvironment) {
    // In test environment: simpler setup without language detection
    i18n.use(initReactI18next).init({
      resources,
      lng: 'de',
      fallbackLng: 'de',
      defaultNS: 'shared',
      interpolation: {
        escapeValue: false, // React protects from XSS
      },
      ns: ['shared'],
      react: {
        useSuspense: false, // Disable suspense for now
      },
    })
  } else {
    // In production: use language detection and LanguageDetector
    i18n
      .use(LanguageDetector) // Detect user language
      .use(initReactI18next) // React integration
      .init({
        resources,
        fallbackLng: 'en',
        defaultNS: 'shared',
        interpolation: {
          escapeValue: false, // React protects from XSS
        },
        ns: ['shared'],
        detection: {
          order: ['localStorage', 'navigator'],
          caches: ['localStorage'],
        },
        react: {
          useSuspense: false, // Disable suspense for now
        },
      })
  }
}

export default i18n
