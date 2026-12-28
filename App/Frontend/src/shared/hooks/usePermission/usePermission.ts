/**
 * Feature-permission check hook and its underlying pure predicate.
 *
 * Backed by AT-137's UserPermission grants (`user.permissions`, added to
 * `User.to_dict()` for AT-166) plus the same admin-bypass rule the
 * backend's `feature_permission_required` decorator enforces —
 * re-implemented here rather than trusting a synthesized "admin has
 * everything" list from the backend, so there is exactly one bypass rule,
 * not two representations of it.
 */

import { useAuth } from '../useAuth'
import { isSuperAdmin } from '@shared/types/auth'
import { permissionKey, type PermissionLevel } from '@shared/constants'

/** Feature areas a demo visitor may use (mirrors the backend demo allowlist, app/core/shared/utils/demo_access.py). */
const DEMO_VISITOR_FEATURES: readonly string[] = ['customers', 'donors', 'items', 'draws']

/**
 * Pure predicate shared between `usePermission` and `getTabItems`
 * (`App/utils/tabItems.tsx`) so both stay in sync on the same bypass/grant order.
 * Grants are `<feature>:<level>` keys (AT-353); a `write` grant also
 * satisfies a `read` check, matching the backend decorator.
 * @param feature - The feature key to check (e.g. 'items', 'draws').
 * @param role - The user's role ('user' | 'admin'), or undefined if unknown.
 * @param permissions - The user's granted keys, or undefined.
 * @param level - The access level needed; defaults to `read`.
 * @returns Whether the user may access the given feature at that level.
 */
export function hasFeaturePermission(
  feature: string,
  role?: string,
  permissions?: string[],
  level: PermissionLevel = 'read'
): boolean {
  if (role === 'admin') return true
  // Demo visitors (AT-152) see the four core areas the backend allowlist opens to them.
  // The backend enforces the allowlist; this only decides which tabs are shown.
  if (role === 'demo') return DEMO_VISITOR_FEATURES.includes(feature)
  const granted = permissions ?? []
  if (granted.includes(permissionKey(feature, 'write'))) return true
  return level === 'read' && granted.includes(permissionKey(feature, 'read'))
}

/**
 * Hook for checking whether the logged-in user has a given feature
 * permission. Returns false for logged-out users and SuperAdmin principals
 * — SuperAdmins use their own platform-level shell, not the org-scoped,
 * permission-gated UI this hook guards (see MainContent.tsx's isSuperAdmin
 * branch).
 * @param feature - The feature key to check (e.g. 'items', 'draws').
 * @param level - The access level needed; defaults to `read`. Use `write`
 *   to decide whether create/edit/delete actions may be shown.
 * @returns Whether the current user may access the given feature at that level.
 */
export function usePermission(feature: string, level: PermissionLevel = 'read'): boolean {
  const { user } = useAuth()
  if (!user || isSuperAdmin(user)) return false
  return hasFeaturePermission(feature, user.role, user.permissions, level)
}
