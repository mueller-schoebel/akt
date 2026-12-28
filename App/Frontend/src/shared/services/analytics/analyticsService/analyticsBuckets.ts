import type { CountBucket } from './analyticsCatalog'

/**
 * Maps a raw number onto its privacy bucket (raw counts are never sent).
 * @param value - Non-negative count, row number or page number.
 * @returns The bucket label from the concept's closed set.
 */
export function toCountBucket(value: number): CountBucket {
  if (!(value >= 1)) return '0'
  if (value <= 3) return '1-3'
  if (value <= 10) return '4-10'
  if (value <= 50) return '11-50'
  return '>50'
}
