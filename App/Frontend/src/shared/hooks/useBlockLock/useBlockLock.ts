import { useYearHasDraw } from '../useYearHasDraw'

/**
 * Whether blocks may be created, edited or deleted. Like the backend, this looks
 * at the calendar year (UTC), not at the selected year: blocks have no year.
 * @returns The calendar year, whether it has a draw, and whether blocks are locked
 * (also while that is still unknown).
 */
export function useBlockLock() {
  const year = new Date().getUTCFullYear()
  const { hasDraw, isLoading } = useYearHasDraw(year)
  return { year, hasDraw, isLocked: hasDraw || isLoading }
}
