import type { DrawResult, DrawAssignment } from '@shared/types/draw'

/**
 * Returns a new DrawResult with one assignment replaced by its updated version.
 * @param latestDraw - The current draw result, or null.
 * @param updated - The updated assignment to merge in.
 * @returns A new DrawResult with the assignment replaced, or null if there is no current draw.
 */
export function applyAssignmentUpdate(
  latestDraw: DrawResult | null,
  updated: DrawAssignment
): DrawResult | null {
  if (!latestDraw) return null
  return {
    ...latestDraw,
    results: {
      ...latestDraw.results,
      assignments: latestDraw.results.assignments.map((a) => (a.id === updated.id ? updated : a)),
    },
  }
}
