import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  THEME_STORAGE_KEY,
  applyResolvedTheme,
  readStoredMode,
  resolveMode,
  storeMode,
} from './themeMode'
import { palettes } from '@shared/styles/tokens'

afterEach(() => {
  vi.restoreAllMocks()
  window.localStorage.clear()
  document.head.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.remove())
})

describe('readStoredMode / storeMode (AT-292)', () => {
  it('defaults to system when nothing is stored', () => {
    expect(readStoredMode()).toBe('system')
  })

  it('round-trips a stored mode', () => {
    storeMode('dark')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
    expect(readStoredMode()).toBe('dark')
  })

  it('ignores invalid stored values', () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, 'purple')
    expect(readStoredMode()).toBe('system')
  })

  it('does not throw when storage throws on read or write', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    expect(readStoredMode()).toBe('system')
    expect(() => storeMode('light')).not.toThrow()
  })
})

describe('resolveMode', () => {
  it('follows the OS only for system', () => {
    expect(resolveMode('system', true)).toBe('dark')
    expect(resolveMode('system', false)).toBe('light')
    expect(resolveMode('light', true)).toBe('light')
    expect(resolveMode('dark', false)).toBe('dark')
  })
})

describe('applyResolvedTheme', () => {
  it('sets data-theme and creates/updates the theme-color meta', () => {
    applyResolvedTheme('dark')
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    const meta = () => document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]')
    expect(meta()).toHaveLength(1)
    expect(meta()[0].content).toBe(palettes.dark.primary)
    applyResolvedTheme('light')
    expect(meta()).toHaveLength(1)
    expect(meta()[0].content).toBe(palettes.light.primary)
  })
})
