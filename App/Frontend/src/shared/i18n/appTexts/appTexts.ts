/**
 * Adds the texts of the signed-in screens to i18next (#64). Import it for its side effect
 * from the signed-in shell, so the login page does not download these texts.
 */
import i18n from '../i18n'
import de from 'virtual:locales/de/app'
import en from 'virtual:locales/en/app'

i18n.addResourceBundle('de', 'shared', de, true, false)
i18n.addResourceBundle('en', 'shared', en, true, false)
