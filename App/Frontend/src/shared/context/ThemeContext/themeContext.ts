import { createContext } from 'react'
import type { ResolvedTheme } from '@shared/styles/tokens'
import type { ThemeMode } from './themeMode'

interface ThemeContextType {
  /** The user's choice (light / dark / system). */
  mode: ThemeMode
  /** The theme actually in effect. */
  resolved: ResolvedTheme
  /** Changes and persists the choice. */
  setMode: (mode: ThemeMode) => void
}

export const ThemeContext = createContext<ThemeContextType | undefined>(undefined)
export type { ThemeContextType }
