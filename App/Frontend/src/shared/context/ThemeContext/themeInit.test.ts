import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { palettes } from '@shared/styles/tokens'
import { THEME_MODES, THEME_STORAGE_KEY, resolveMode, type ThemeMode } from './themeMode'

/** Same source the browser loads before React (index.html -> /theme-init.js). */
const script = readFileSync(resolve(__dirname, '../../../../public/theme-init.js'), 'utf8')
const run = () => new Function(script)()

afterEach(() => {
  vi.restoreAllMocks()
  window.localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
  document.head.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.remove())
})

const stubOs = (dark: boolean) => {
  window.matchMedia = vi
    .fn()
    .mockReturnValue({ matches: dark }) as unknown as typeof window.matchMedia
}

describe('public/theme-init.js (flash prevention, AT-292)', () => {
  it.each(
    THEME_MODES.flatMap((m) => [
      [m, true],
      [m, false],
    ]) as [ThemeMode, boolean][]
  )('agrees with resolveMode for stored=%s, osDark=%s', (mode, osDark) => {
    stubOs(osDark)
    window.localStorage.setItem(THEME_STORAGE_KEY, mode)
    run()
    expect(document.documentElement.getAttribute('data-theme')).toBe(resolveMode(mode, osDark))
  })

  it('falls back to the OS preference when storage throws', () => {
    stubOs(true)
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    run()
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
  })

  it.each([true, false])(
    'creates the theme-color meta from the matching palette before React mounts (osDark=%s)',
    (osDark) => {
      stubOs(osDark)
      run()
      const metas = document.head.querySelectorAll('meta[name="theme-color"]')
      expect(metas).toHaveLength(1)
      expect((metas[0] as HTMLMetaElement).content).toBe(
        palettes[osDark ? 'dark' : 'light'].primary
      )
    }
  )

  it('reuses an existing theme-color meta instead of adding a second one', () => {
    stubOs(false)
    run()
    run()
    expect(document.head.querySelectorAll('meta[name="theme-color"]')).toHaveLength(1)
  })
})
