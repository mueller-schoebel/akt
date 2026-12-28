import { createContext } from 'react'
import type { User } from '@shared/types'

interface AppState {
  user: User | null
  isLoading: boolean
  error: string | null
  theme: 'light' | 'dark'
}

type AppAction =
  | { type: 'SET_USER'; payload: User | null }
  | { type: 'SET_LOADING'; payload: boolean }
  | { type: 'SET_ERROR'; payload: string | null }
  | { type: 'SET_THEME'; payload: 'light' | 'dark' }
  | { type: 'RESET_STATE' }

const initialState: AppState = {
  user: null,
  isLoading: false,
  error: null,
  theme: 'light',
}

/**
 * Reducer function that updates application state based on dispatched actions.
 * @param state - Current application state
 * @param action - Action object with type and payload
 * @returns Updated state object
 */
const appReducer = (state: AppState, action: AppAction): AppState => {
  switch (action.type) {
    case 'SET_USER':
      return { ...state, user: action.payload, error: null }
    case 'SET_LOADING':
      return { ...state, isLoading: action.payload }
    case 'SET_ERROR':
      return { ...state, error: action.payload, isLoading: false }
    case 'SET_THEME':
      return { ...state, theme: action.payload }
    case 'RESET_STATE':
      return initialState
    default:
      return state
  }
}

interface AppContextType {
  state: AppState
  dispatch: React.Dispatch<AppAction>
  actions: {
    setUser: (user: User | null) => void
    setLoading: (loading: boolean) => void
    setError: (error: string | null) => void
    setTheme: (theme: 'light' | 'dark') => void
    resetState: () => void
  }
}

export const AppContext = createContext<AppContextType | undefined>(undefined)
export type { AppState, AppAction, AppContextType }
export { appReducer, initialState }
