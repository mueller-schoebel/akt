/**
 * Persists a de-duplicated list of watched winning numbers in localStorage,
 * scoped per organization and per year (the same device may watch numbers
 * across multiple orgs' calendars, and a winning number is only unique
 * within one org *and* one year — see `WinningNumber`'s
 * `UniqueConstraint("number", "year")` on the backend).
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { isValidWinningNumber } from '../../utils/isValidWinningNumber'

/**
 * Builds the per-org, per-year localStorage key for the watched-numbers list.
 * @param orgSlug - The organization's public slug.
 * @param year - The calendar year the watch list applies to.
 * @returns The storage key scoped to this org and year.
 */
function storageKey(orgSlug: string, year: number): string {
  return `customer-pwa:watched-numbers:${orgSlug}:${year}`
}

/**
 * Reads the currently stored watched numbers for an org/year, defaulting to
 * an empty list on missing/invalid/corrupted data.
 * @param orgSlug - The organization's public slug.
 * @param year - The calendar year the watch list applies to.
 * @returns The stored watched numbers, or an empty array if none/invalid.
 */
function readStoredNumbers(orgSlug: string, year: number): number[] {
  try {
    const raw = localStorage.getItem(storageKey(orgSlug, year))
    const parsed: unknown = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((n): n is number => typeof n === 'number') : []
  } catch {
    return []
  }
}

/** Return shape of {@link useWatchedNumbers}. */
export interface UseWatchedNumbersResult {
  watchedNumbers: number[]
  addNumber: (n: number) => void
  removeNumber: (n: number) => void
}

/**
 * Manages the guest-mode watch list for one organization's calendar year.
 * @param orgSlug - The organization's public slug, used to scope the storage key.
 * @param year - The calendar year currently shown, used to scope the storage key.
 * @returns The current watched numbers and mutators for them.
 */
export function useWatchedNumbers(orgSlug: string, year: number): UseWatchedNumbersResult {
  const [watchedNumbers, setWatchedNumbers] = useState<number[]>(() =>
    readStoredNumbers(orgSlug, year)
  )

  // The screen switching its year state re-renders this hook with a new
  // `year` but does not remount it, so the lazy useState initializer above
  // only ever runs once. Re-reading in an effect would let the write effect
  // below fire first with the stale `watchedNumbers` closure and briefly
  // overwrite the new key's storage entry, so the re-read happens
  // synchronously during render instead (React's documented "adjusting state
  // when props change" pattern), which forces the re-render to happen before
  // the write effect ever sees the new key.
  const currentKey = storageKey(orgSlug, year)
  const keyRef = useRef(currentKey)
  if (keyRef.current !== currentKey) {
    keyRef.current = currentKey
    setWatchedNumbers(readStoredNumbers(orgSlug, year))
  }

  useEffect(() => {
    if (!orgSlug) return
    localStorage.setItem(storageKey(orgSlug, year), JSON.stringify(watchedNumbers))
  }, [orgSlug, year, watchedNumbers])

  const addNumber = useCallback((n: number) => {
    if (!isValidWinningNumber(n)) return
    setWatchedNumbers((prev) => (prev.includes(n) ? prev : [...prev, n]))
  }, [])

  const removeNumber = useCallback((n: number) => {
    setWatchedNumbers((prev) => prev.filter((existing) => existing !== n))
  }, [])

  return { watchedNumbers, addNumber, removeNumber }
}
