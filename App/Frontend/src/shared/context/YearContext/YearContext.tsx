import React, { useEffect, useState, type ReactNode } from 'react'
import { YEAR_QUERY_PARAM } from '@shared/constants/app'
import { readUrlParam, writeUrlParam } from '@shared/utils/urlState'
import { YearContext } from './yearContext'

const YEAR_STORAGE_KEY = 'tombola_current_year'
const YEAR_MIN = 2020
const YEAR_MAX = 2100

/**
 * Parses and validates a year value, returning it only if within range.
 * @param value - Raw value to parse (e.g. from a URL param or localStorage).
 * @returns The valid year, or `null` if `value` is missing/invalid/out of range.
 */
function parseValidYear(value: string | null): number | null {
  if (!value) return null
  const year = parseInt(value, 10)
  return !isNaN(year) && year >= YEAR_MIN && year <= YEAR_MAX ? year : null
}

/**
 * Resolves the initial year: URL param takes precedence, then localStorage,
 * then the current calendar year.
 * @returns The year to initialize the provider's state with.
 */
function resolveInitialYear(): number {
  const urlYear = parseValidYear(readUrlParam(YEAR_QUERY_PARAM))
  if (urlYear) return urlYear
  return parseValidYear(localStorage.getItem(YEAR_STORAGE_KEY)) ?? new Date().getFullYear()
}

interface YearProviderProps {
  children: ReactNode
}

/**
 * Year Context Provider Component
 *
 * Manages the current tombola year selection as pure client/session state
 * (AT-142): the URL's `aktuelles_jahr` param takes precedence on first
 * load and then mirrors the selection (#181), localStorage persists the choice across page loads — there is
 * no backend-persisted "current year" shared across users/tabs anymore.
 * @param props - Provider props
 * @param props.children - React child elements to wrap with year context
 * @returns React element providing YearContext to children
 */
export const YearProvider: React.FC<YearProviderProps> = ({ children }) => {
  const [currentYear, setCurrentYear] = useState<number>(resolveInitialYear)

  // The year is part of every view, so the address always names it (#181).
  useEffect(() => {
    writeUrlParam(YEAR_QUERY_PARAM, String(currentYear))
  }, [currentYear])

  /**
   * Sets the current year in the application.
   *
   * Persists the year to localStorage and updates local state. Validates
   * that year is between 2020 and 2100.
   * @param year - The year to set (must be between 2020 and 2100)
   * @returns Promise that resolves once the year is updated.
   * @throws {Error} If year is outside valid range (2020-2100)
   */
  const setYear = async (year: number): Promise<void> => {
    if (year < YEAR_MIN || year > YEAR_MAX) {
      throw new Error('Jahr muss zwischen 2020 und 2100 liegen')
    }
    localStorage.setItem(YEAR_STORAGE_KEY, String(year))
    setCurrentYear(year)
  }

  return (
    <YearContext.Provider value={{ currentYear, setYear, isLoading: false }}>
      {children}
    </YearContext.Provider>
  )
}
