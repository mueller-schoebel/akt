import fs from 'node:fs'
import path from 'node:path'
import type { Plugin } from 'vite'

/** Top-level sections of the locale files that are needed before sign-in (#64). */
const LOGIN_SECTIONS = [
  'auth',
  'common',
  'environment_banner',
  'error_boundary',
  'errors',
  'pwa',
  'theme',
]

const PREFIX = 'virtual:locales/'

/**
 * Splits each `shared.<lang>.json` into two modules, so the login page does not download the
 * texts of the signed-in screens: `virtual:locales/<lang>/login` holds {@link LOGIN_SECTIONS},
 * `virtual:locales/<lang>/app` everything else. The JSON files stay the only source.
 * @param localeDir - Directory of the locale files.
 * @returns The Vite plugin.
 */
export function localePartsPlugin(localeDir: string): Plugin {
  return {
    name: 'locale-parts',
    /**
     * Claims the virtual module ids.
     * @param id - Imported id.
     * @returns The resolved id, or `undefined` for other imports.
     */
    resolveId: (id) => (id.startsWith(PREFIX) ? `\0${id}` : undefined),
    /**
     * Builds one half of a locale file.
     * @param id - Resolved module id.
     * @returns The module code, or `undefined` for other modules.
     */
    load(id) {
      if (!id.startsWith(`\0${PREFIX}`)) return undefined
      const [lang, part] = id.slice(PREFIX.length + 1).split('/')
      const file = path.join(localeDir, `shared.${lang}.json`)
      this.addWatchFile(file)
      const texts = JSON.parse(fs.readFileSync(file, 'utf8')) as Record<string, unknown>
      const selected = Object.entries(texts).filter(
        ([section]) => LOGIN_SECTIONS.includes(section) === (part === 'login')
      )
      // JSON.parse of a string is parsed faster than an object literal of this size.
      const json = JSON.stringify(Object.fromEntries(selected))
      return `export default JSON.parse(${JSON.stringify(json)})`
    },
  }
}
