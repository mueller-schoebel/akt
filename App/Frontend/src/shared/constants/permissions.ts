/**
 * Permission feature constants
 *
 * Mirrors the backend's `PERMISSION_FEATURES` (app/core/config/constants.py,
 * AT-137) — the full set of feature keys a user can be individually
 * granted. Kept in the same order as the backend list so admin UI checkbox
 * ordering matches; update both lists together when a feature is added.
 */

export const PERMISSION_FEATURES = [
  'items',
  'customers',
  'donors',
  'draws',
  'reports',
  'analytics',
] as const

/** A single feature key from {@link PERMISSION_FEATURES}. */
export type PermissionFeature = (typeof PERMISSION_FEATURES)[number]

/**
 * Access levels per feature (AT-353). Mirrors the backend's
 * `PERMISSION_LEVELS`; `write` always implies `read`.
 */
export const PERMISSION_LEVELS = ['read', 'write'] as const

/** A single access level from {@link PERMISSION_LEVELS}. */
export type PermissionLevel = (typeof PERMISSION_LEVELS)[number]

/**
 * Builds the stored grant key for a feature and level, e.g. `donors:read`.
 * @param feature - The feature key.
 * @param level - The access level.
 * @returns The `<feature>:<level>` grant key.
 */
export function permissionKey(feature: string, level: PermissionLevel): string {
  return `${feature}:${level}`
}
