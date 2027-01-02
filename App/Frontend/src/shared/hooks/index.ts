import { useState, useEffect } from 'react'

// Export useAuth hook
export { useAuth } from './useAuth'
export { useLanguage } from './useLanguage'
export { useYearHasDraw } from './useYearHasDraw'
export { useBlockLock } from './useBlockLock'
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
export { useMarkDirty } from './useDiscardGuard/discardGuardContext'
