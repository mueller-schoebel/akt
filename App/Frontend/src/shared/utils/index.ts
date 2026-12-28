import { ApiError } from '@shared/types'
import type { EnvConfig } from '@shared/types'

/**
 * Lädt Umgebungsvariablen und gibt eine typisierte Konfiguration zurück
 * @returns Object containing API base URL, timeout, app name, and version from environment variables
 */
export const getEnvConfig = (): EnvConfig => {
  return {
    // localhost is a development default only; production builds require VITE_API_BASE_URL (vite.config.ts).
    apiBaseUrl: import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://localhost:5000' : ''),
    apiTimeout: Number(import.meta.env.VITE_API_TIMEOUT) || 10000,
    appName: import.meta.env.VITE_APP_NAME || 'App',
    appVersion: import.meta.env.VITE_APP_VERSION || '1.0.0',
    productionUrl: import.meta.env.VITE_PRODUCTION_URL || '',
  }
}

/**
 * Validiert eine E-Mail-Adresse
 * @param email - The email address string to validate
 * @returns Boolean indicating whether the email format is valid
 */
export const isValidEmail = (email: string): boolean => {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
  return emailRegex.test(email)
}

/**
 * Formatiert ein Datum in ein deutsches Format
 * @param date - The Date object to format
 * @returns Formatted date string in German locale (DD.MM.YYYY HH:MM)
 */
export const formatDateGerman = (date: Date): string => {
  return new Intl.DateTimeFormat('de-DE', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

/**
 * Formatiert eine Zahl mit lokalisiertem Tausendertrennpunkt und Dezimalkomma
 * @param value - Value to format
 * @param locale - Locale string (e.g., 'de-DE', 'en-US')
 * @returns Formatted number string with locale-specific separators
 */
export const formatNumber = (
  value: number | string | null | undefined,
  locale: string = 'de-DE'
): string => {
  if (value === null || value === undefined || value === '') return ''

  const num = typeof value === 'string' ? parseFloat(value) : value
  if (isNaN(num)) return ''

  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num)
}

/**
 * Debounce-Funktion für Performance-Optimierung
 * @template T - Type of the function being debounced
 * @param func - The function to debounce
 * @param delay - Debounce delay in milliseconds
 * @returns Debounced function that delays execution until no further calls occur
 */
export const debounce = <T extends (...args: unknown[]) => unknown>(
  func: T,
  delay: number
): ((...args: Parameters<T>) => void) => {
  let timeoutId: NodeJS.Timeout
  return (...args: Parameters<T>) => {
    clearTimeout(timeoutId)
    timeoutId = setTimeout(() => func(...args), delay)
  }
}

/**
 * Sichere JSON-Parse-Funktion
 * @template T - Type of the parsed value
 * @param json - JSON string to parse
 * @param fallback - Fallback value if parsing fails
 * @returns Parsed object of type T or the fallback value
 */
export const safeJsonParse = <T>(json: string, fallback: T): T => {
  try {
    return JSON.parse(json)
  } catch {
    return fallback
  }
}

/**
 * Generiert eine zufällige ID
 * @returns Unique random identifier string combining timestamp and random hash
 */
export const generateId = (): string => {
  return Date.now().toString(36) + Math.random().toString(36).substr(2)
}

/**
 * Checks if an error object implements the ApiError interface.
 * @param error - The error to check
 * @returns True if the error matches ApiError structure
 */
export const isApiError = (error: unknown): error is ApiError => {
  return error instanceof ApiError
}

export {
  eventBus,
  EVENTS,
  requestPendingChangeRequestsView,
  consumePendingChangeRequestsView,
} from './eventBus'
export { translateApiError } from './errorMessages'
export { isFormValidationError, scrollToFirstFormError } from './formValidation'
export { getFilenameFromContentDisposition, saveBlob } from './fileDownload'
export { unwrapApiResponse } from './unwrapApiResponse'
export { checkPasswordPolicy, exceedsPasswordByteLimit, meetsPasswordPolicy } from './passwordPolicy'
export { getSafeHttpUrl } from './safeUrl'
export {
  formatCurrency,
  getCurrencyFormat,
  type CurrencyFormat,
} from './currencyFormat'
