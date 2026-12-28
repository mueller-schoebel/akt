/**
 * Validates a candidate watched winning number: must be a positive integer.
 * Shared by `WatchedNumberForm` (form-level validation) and
 * `useWatchedNumbers` (the localStorage-write boundary, which re-validates
 * independently) so the two can't silently drift apart (HAP-32).
 * @param n - The candidate number to validate.
 * @returns True if `n` is a positive integer.
 */
export function isValidWinningNumber(n: number): boolean {
  return Number.isInteger(n) && n > 0
}
