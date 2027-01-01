import { useEffect, useState } from 'react'
import { donatorService } from '@shared/services/donator'

/**
 * Loads how many block assignments switching the donor to one day would remove.
 * @param donatorId - The donor, or undefined while the number is not needed.
 * @returns The number, or undefined while it is unknown (loading, failed, not needed).
 */
export function useRemovableAssignments(donatorId: number | undefined): number | undefined {
  const [count, setCount] = useState<number>()

  useEffect(() => {
    if (donatorId === undefined) return undefined
    let cancelled = false
    donatorService
      .getDonatorById(donatorId)
      .then((donator) => {
        if (!cancelled) setCount(donator.removable_block_assignments)
      })
      .catch(() => {
        // The notice without a number is shown instead.
        if (!cancelled) setCount(undefined)
      })
    return () => {
      cancelled = true
    }
  }, [donatorId])

  return donatorId === undefined ? undefined : count
}
