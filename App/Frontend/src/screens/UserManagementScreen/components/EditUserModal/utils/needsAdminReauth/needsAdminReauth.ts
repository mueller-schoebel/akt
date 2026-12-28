import type { User } from '@shared/types'

/** The edit dialog's current field values; `undefined` while a field is not yet set. */
export interface EditedUserValues {
  role?: User['role']
  email?: string
  isActive?: boolean
}

/**
 * Whether an edit needs the caller's current password: promoting to admin, changing another
 * admin's email (#868), demoting, deactivating or reactivating an admin (#991).
 * A superset of the backend's normalized check; the backend stays authoritative.
 * @param user - The user as loaded into the dialog.
 * @param values - The dialog's current values.
 * @param values.role - The selected role.
 * @param values.email - The entered email.
 * @param values.isActive - The active switch.
 * @returns True when the password field must be shown.
 */
export function needsAdminReauth(user: User | null, { role, email, isActive }: EditedUserValues): boolean {
  if (!user) return false
  if (user.role !== 'admin') return role === 'admin'
  const emailChanged = email !== undefined && email.trim() !== user.email.trim()
  const demoted = role !== undefined && role !== 'admin'
  const activeChanged = isActive !== undefined && isActive !== user.is_active
  return emailChanged || demoted || activeChanged
}
