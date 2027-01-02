import deDE from 'antd/locale/de_DE'
import enUS from 'antd/locale/en_US'
import type { Locale } from 'antd/es/locale'
import type { i18n as I18n } from 'i18next'

/**
 * Declares the language of the shown texts on the page (screen readers, translation offers) and
 * picks the matching Ant Design texts. Uses the resolved language: the browser reports regional
 * codes such as `de-DE`.
 * @param i18n - The i18next instance.
 * @returns The Ant Design locale.
 */
export function applyUiLanguage(i18n: I18n): Locale {
  const isGerman = i18n.resolvedLanguage === 'de'
  document.documentElement.lang = isGerman ? 'de' : 'en'
  return isGerman ? deDE : enUS
}
