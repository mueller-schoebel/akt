/**
 * Theme-mode model and browser side effects (AT-292): the user's choice
 * (light / dark / system), its `localStorage` persistence, resolution against
 * `prefers-color-scheme`, and applying the result to the document.
 *
 * `public/theme-init.js` repeats the read+resolve+attribute steps as a
 * render-blocking script to prevent a flash of the wrong theme; keep both in
 * sync (guarded by `themeInit.test.ts`).
 */
import { palettes, type ResolvedTheme } from '@shared/styles/tokens'

/** The user's selectable choice; `system` follows the OS. */
export type ThemeMode = 'light' | 'dark' | 'system'

/** All modes in display order. */
export const THEME_MODES: readonly ThemeMode[] = ['light', 'dark', 'system']

/** `localStorage` key holding the chosen mode. */
export const THEME_STORAGE_KEY = 'theme-mode'

/** Media query that matches when the OS prefers a dark colour scheme. */
export const DARK_MEDIA_QUERY = '(prefers-color-scheme: dark)'

/**
 * Type guard for a persisted/untrusted value.
 * @param value - Candidate value.
 * @returns True when it is a valid {@link ThemeMode}.
 */
export const isThemeMode = (value: unknown): value is ThemeMode =>
  THEME_MODES.includes(value as ThemeMode)

/**
 * Reads the stored mode; storage that is unavailable or throws yields `system`.
 * @returns The persisted mode or `system`.
 */
export function readStoredMode(): ThemeMode {
  try {
    const value = window.localStorage.getItem(THEME_STORAGE_KEY)
    return isThemeMode(value) ? value : 'system'
  } catch {
    return 'system'
  }
}

/**
 * Persists the mode; failures (private mode, blocked storage) are ignored.
 * @param mode - Mode to store.
 */
export function storeMode(mode: ThemeMode): void {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, mode)
  } catch {
    // Storage unavailable: the choice still applies for this session.
  }
}

/**
 * Whether the OS currently prefers dark.
 * @returns True when `prefers-color-scheme: dark` matches.
 */
export const systemPrefersDark = (): boolean =>
  typeof window.matchMedia === 'function' && window.matchMedia(DARK_MEDIA_QUERY).matches

/**
 * Resolves a mode to a concrete theme.
 * @param mode - The user's choice.
 * @param prefersDark - OS preference, used for `system`.
 * @returns `light` or `dark`.
 */
export const resolveMode = (mode: ThemeMode, prefersDark: boolean): ResolvedTheme =>
  mode === 'system' ? (prefersDark ? 'dark' : 'light') : mode

/**
 * Applies a resolved theme to the document: `data-theme` (drives the CSS
 * variables) and the `theme-color` meta (browser/PWA chrome colour).
 * @param resolved - Theme to apply.
 */
export function applyResolvedTheme(resolved: ResolvedTheme): void {
  document.documentElement.setAttribute('data-theme', resolved)
  let meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  if (!meta) {
    meta = document.createElement('meta')
    meta.name = 'theme-color'
    document.head.appendChild(meta)
  }
  meta.content = palettes[resolved].primary
}
