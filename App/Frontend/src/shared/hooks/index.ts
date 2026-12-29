import { useState, useEffect } from 'react'
import { translateApiError } from '@shared/utils'
import i18n from '@shared/i18n/i18n'

// Export useAuth hook
export { useAuth } from './useAuth'
export { useLanguage } from './useLanguage'
export { useYearHasDraw } from './useYearHasDraw'
export { useDonatorLogo } from './useDonatorLogo'
export { useSystemCapabilities } from './useSystemCapabilities'
export { useYearMetadataStatus } from './useYearMetadataStatus'
export { usePermission, hasFeaturePermission } from './usePermission'
export { useIsMobile } from './useIsMobile'
export { useCoarsePointer } from './useCoarsePointer'
export { usePageViewTracking } from './usePageViewTracking'
export { useFormTracking } from './useFormTracking'
export { useUrlState } from './useUrlState'
export { useInstallPrompt } from './useInstallPrompt'

/**
 * Hook for managing API calls with loading and error states
 * @template T - Type of the API response data
 * @returns Object with data, loading, error states and execute/reset functions
 */
export const useApi = <T>() => {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  /**
   * Executes an async API call and updates state with result
   * @param apiCall - Function that returns a Promise with the API response
   * @returns Promise resolving to the API response data
   */
  const execute = async (apiCall: () => Promise<T>) => {
    try {
      setLoading(true)
      setError(null)
      const result = await apiCall()
      setData(result)
      return result
    } catch (err) {
      const errorMessage = translateApiError(err, i18n.t('errors.network_error'))
      setError(errorMessage)
      throw err
    } finally {
      setLoading(false)
    }
  }

  /**
   * Resets all state (data, error, loading) to initial values
   */
  const reset = () => {
    setData(null)
    setError(null)
    setLoading(false)
  }

  return { data, loading, error, execute, reset }
}

/**
 * Hook for debouncing values to optimize performance
 * @template T - Type of the value being debounced
 * @param value - The value to debounce
 * @param delay - Debounce delay in milliseconds
 * @returns Debounced value that updates after the delay
 */
export const useDebounce = <T>(value: T, delay: number): T => {
  const [debouncedValue, setDebouncedValue] = useState<T>(value)

  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedValue(value)
    }, delay)

    return () => {
      clearTimeout(handler)
    }
  }, [value, delay])

  return debouncedValue
}

/**
 * Hook for tracking online/offline connection status
 * @returns Boolean indicating whether the application is currently online
 */
export const useOnlineStatus = () => {
  const [isOnline, setIsOnline] = useState<boolean>(navigator.onLine)

  useEffect(() => {
    /**
     * Handles online event
     * @returns void
     */
    const handleOnline = () => setIsOnline(true)
    /**
     * Handles offline event
     * @returns void
     */
    const handleOffline = () => setIsOnline(false)

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [])

  return isOnline
}
