import { createInstance } from 'i18next'
import deDE from 'antd/locale/de_DE'
import enUS from 'antd/locale/en_US'
import { describe, expect, it } from 'vitest'
import { applyUiLanguage } from './uiLanguage'

describe('applyUiLanguage', () => {
  it.each([
    ['de', 'de', deDE],
    ['de-DE', 'de', deDE],
    ['de-AT', 'de', deDE],
    ['en-US', 'en', enUS],
    // No French texts: the page shows English, so it must say so.
    ['fr-FR', 'en', enUS],
  ])('matches component texts and page language for %s', async (lng, pageLanguage, locale) => {
    const i18n = createInstance()
    await i18n.init({ lng, fallbackLng: 'en', resources: { de: { translation: { a: 'a' } }, en: { translation: { a: 'a' } } } })
    expect(applyUiLanguage(i18n)).toBe(locale)
    expect(document.documentElement.lang).toBe(pageLanguage)
  })
})
