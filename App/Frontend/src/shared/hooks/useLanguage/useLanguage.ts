/**
 * Hook for managing i18n language switching.
 * Provides current language and function to change it.
 *
 * Usage:
 *   const { language, changeLanguage } = useLanguage()
 *   changeLanguage('de') // Switch to German
 *   changeLanguage('en') // Switch to English
 */

import { useTranslation } from 'react-i18next'
import { SUPPORTED_LANGUAGES } from '@shared/i18n/i18n'

/**
 * Hook for managing i18n language switching.
 * Provides current language and function to change it.
 * @returns Object containing current language, changeLanguage function, and supported languages.
 */
export function useLanguage() {
  const { i18n } = useTranslation()

  const language = (i18n.language || 'en') as keyof typeof SUPPORTED_LANGUAGES

  /**
   * Changes the current language.
   * @param lang - The language code to switch to.
   */
  const changeLanguage = (lang: keyof typeof SUPPORTED_LANGUAGES) => {
    i18n.changeLanguage(lang)
  }

  return {
    language,
    changeLanguage,
    supportedLanguages: SUPPORTED_LANGUAGES,
  }
}
