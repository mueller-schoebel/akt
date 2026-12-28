/**
 * PermissionGuard Component
 * Hides its children when the logged-in user lacks the given feature
 * permission. Thin JSX wrapper around usePermission (AT-166) — use the hook
 * directly for non-JSX call sites (e.g. filtering an array).
 */

import type { ReactNode } from 'react'
import { usePermission } from '@shared/hooks'
import type { PermissionLevel } from '@shared/constants'

/**
 * Props for {@link PermissionGuard}.
 */
export interface PermissionGuardProps {
  /** The feature key required to see `children` (e.g. 'items', 'draws'). */
  feature: string
  /** The access level required (AT-353); defaults to `read`. */
  level?: PermissionLevel
  /** Content to render when the current user has the given feature permission. */
  children: ReactNode
}

/**
 * Renders `children` only if the current user has the given feature permission.
 * @param root0 - Component props
 * @param root0.feature - The feature key required to see the children.
 * @param root0.level - The access level required; defaults to `read`.
 * @param root0.children - Content to render when permitted.
 * @returns The children, or null when the user lacks the permission.
 */
export function PermissionGuard({ feature, level = 'read', children }: PermissionGuardProps) {
  const allowed = usePermission(feature, level)
  if (!allowed) return null
  return <>{children}</>
}
