/**
 * Application context hook module.
 *
 * Provides access to global application state and configuration.
 */

import { useContext } from 'react'
import { AppContext, type AppContextType } from './appContext'

/**
 * Hook for accessing application context.
 *
 * Provides global application state, settings, and UI state that needs to be
 * available across all components. Must be used within an AppProvider.
 * @returns {AppContextType} Application context with global state and methods
 * @throws {Error} If hook is used outside AppProvider component
 * @example
 * ```typescript
 * function Header() {
 *   const { appTitle, notifications, clearNotifications } = useAppContext();
 *
 *   return (
 *     <header>
 *       <h1>{appTitle}</h1>
 *       <button onClick={clearNotifications}>
 *         Notifications ({notifications.length})
 *       </button>
 *     </header>
 *   );
 * }
 * ```
 */
export const useAppContext = (): AppContextType => {
  const context = useContext(AppContext)
  if (context === undefined) {
    throw new Error('useAppContext must be used within an AppProvider')
  }
  return context
}
