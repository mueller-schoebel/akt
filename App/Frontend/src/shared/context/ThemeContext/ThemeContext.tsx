import { flushSync } from 'react-dom'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { ConfigProvider } from 'antd'
import { createAntDesignTheme } from '@shared/styles'
import { ThemeContext } from './themeContext'
import {
  DARK_MEDIA_QUERY,
  THEME_STORAGE_KEY,
  applyResolvedTheme,
  isThemeMode,
  readStoredMode,
  resolveMode,
  storeMode,
  systemPrefersDark,
  type ThemeMode,
} from './themeMode'

/**
 * Provides the light/dark/system theme (AT-292): persists the choice, follows
 * OS changes while on `system` and other tabs' choice, keeps `data-theme` and
 * `theme-color` in sync, and feeds Ant Design the matching theme (dark algorithm
 * plus the dark palette). While printing it temporarily forces the light theme so
 * printouts stay light (AT-293). Must wrap everything that renders themed UI.
 * @param props - Component props.
 * @param props.children - Application subtree.
 * @returns The provider wrapping `children` in a themed Ant Design ConfigProvider.
 */
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<ThemeMode>(readStoredMode)
  const [prefersDark, setPrefersDark] = useState<boolean>(systemPrefersDark)
  const [printing, setPrinting] = useState(false)
  // Print output stays on the light palette whatever the screen theme (AT-293).
  const resolved = printing ? 'light' : resolveMode(mode, prefersDark)

  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return undefined
    const query = window.matchMedia(DARK_MEDIA_QUERY)
    /**
     * Tracks the OS colour-scheme preference.
     * @param event - Media query change event.
     */
    const onChange = (event: MediaQueryListEvent) => {
      setPrefersDark(event.matches)
    }
    query.addEventListener('change', onChange)
    return () => query.removeEventListener('change', onChange)
  }, [])

  useEffect(() => {
    /**
     * Adopts a mode chosen in another tab.
     * @param event - Storage event.
     */
    const onStorage = (event: StorageEvent) => {
      if (event.key === THEME_STORAGE_KEY && isThemeMode(event.newValue)) {
        setModeState(event.newValue)
      }
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  useEffect(() => {
    /**
     * Switches to light before the browser lays out the print view. `flushSync`
     * so Ant Design's CSS-in-JS and `data-theme` are updated before printing.
     */
    const onBeforePrint = () => {
      flushSync(() => setPrinting(true))
    }
    /** Restores the chosen theme once printing finished or was cancelled. */
    const onAfterPrint = () => {
      setPrinting(false)
    }
    window.addEventListener('beforeprint', onBeforePrint)
    window.addEventListener('afterprint', onAfterPrint)
    return () => {
      window.removeEventListener('beforeprint', onBeforePrint)
      window.removeEventListener('afterprint', onAfterPrint)
    }
  }, [])

  useEffect(() => applyResolvedTheme(resolved), [resolved])

  const setMode = useCallback((next: ThemeMode) => {
    storeMode(next)
    setModeState(next)
  }, [])

  const value = useMemo(() => ({ mode, resolved, setMode }), [mode, resolved, setMode])
  const antTheme = useMemo(() => createAntDesignTheme(resolved), [resolved])

  return (
    <ThemeContext.Provider value={value}>
      <ConfigProvider theme={antTheme}>{children}</ConfigProvider>
    </ThemeContext.Provider>
  )
}
