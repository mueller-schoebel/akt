import type { ProfileUpdateData } from '@shared/types/auth'

/** Values of the profile dialog's form. */
export interface ProfileFormValues {
  email: string
  password?: string
  confirm_password?: string
  current_password: string
}

/**
 * Builds the `PUT /api/auth/profile` payload from the dialog's values, sending only what
 * changed: the email only if it differs (after trimming) from the current one, the password
 * only if one was entered.
 * @param values - The validated form values.
 * @param currentEmail - The signed-in user's current email.
 * @returns The payload, or null if neither the email nor the password changed.
 */
export function buildProfilePayload(values: ProfileFormValues, currentEmail: string): ProfileUpdateData | null {
  const payload: ProfileUpdateData = { current_password: values.current_password }
  const email = values.email.trim()
  if (email !== currentEmail.trim()) {
    payload.email = email
  }
  if (values.password) {
    payload.password = values.password
  }
  return payload.email === undefined && payload.password === undefined ? null : payload
}
