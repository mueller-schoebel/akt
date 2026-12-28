import React, { useReducer, type ReactNode } from 'react'
import type { User } from '@shared/types'
import { AppContext, appReducer, initialState } from './appContext'

interface AppProviderProps {
  children: ReactNode
}

/**
 * Application State Provider Component
 *
 * Provides global application state to child components, including user,
 * loading, theme, and error state with dispatch actions.
 * @param props - Provider props
 * @param props.children - React child elements to wrap with app context
 * @returns React element providing AppContext to children
 */
export const AppProvider: React.FC<AppProviderProps> = ({ children }) => {
  const [state, dispatch] = useReducer(appReducer, initialState)

  const actions = {
    /**
     * Sets the current user in application state.
     * @param user - User object or null to clear user
     * @returns void
     */
    setUser: (user: User | null) => dispatch({ type: 'SET_USER', payload: user }),
    /**
     * Sets the global loading state.
     * @param loading - Whether application is loading
     * @returns void
     */
    setLoading: (loading: boolean) => dispatch({ type: 'SET_LOADING', payload: loading }),
    /**
     * Sets an error message in application state.
     * @param error - Error message or null to clear error
     * @returns void
     */
    setError: (error: string | null) => dispatch({ type: 'SET_ERROR', payload: error }),
    /**
     * Changes the application theme.
     * @param theme - Theme to set ('light' or 'dark')
     * @returns void
     */
    setTheme: (theme: 'light' | 'dark') => dispatch({ type: 'SET_THEME', payload: theme }),
    /**
     * Resets application state to initial values.
     * @returns void
     */
    resetState: () => dispatch({ type: 'RESET_STATE' }),
  }

  return <AppContext.Provider value={{ state, dispatch, actions }}>{children}</AppContext.Provider>
}
