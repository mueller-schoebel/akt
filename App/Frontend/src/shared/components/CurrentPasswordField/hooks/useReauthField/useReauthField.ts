import { useEffect, useState } from 'react'
import type { FormInstance } from 'antd'
import { isApiError } from '@shared/utils'

/** State returned by {@link useReauthField}. */
interface ReauthFieldState {
  /** True once the backend asked for re-authentication; show the field even if the local rule would not. */
  forced: boolean
  /** Reacts to a failed submit: reveal the field on `auth.reauth_required`, clear it on `auth.reauth_invalid`. */
  handleReauthError: (error: unknown) => void
}

/**
 * Keeps the current-password field of a user-management modal in sync with the backend's
 * re-auth errors (#868). The local "needs re-auth" rule mirrors the backend, but the backend
 * is authoritative: when it answers `auth.reauth_required`, the field appears; after
 * `auth.reauth_invalid` the wrong password is cleared so it is not resubmitted.
 * @param form - The modal's form instance.
 * @param open - Whether the modal is open; closing it resets the forced state.
 * @returns The forced flag and the error handler for the modal's submit catch block.
 */
export function useReauthField(form: FormInstance, open: boolean): ReauthFieldState {
  const [forced, setForced] = useState(false)

  useEffect(() => {
    if (!open) {
      setForced(false)
    }
  }, [open])

  /**
   * Reacts to a failed submit of the modal.
   * @param error - The error the submit failed with.
   */
  const handleReauthError = (error: unknown) => {
    if (!isApiError(error)) return
    if (error.errorCode === 'auth.reauth_required') {
      setForced(true)
    } else if (error.errorCode === 'auth.reauth_invalid') {
      form.setFieldValue('current_password', '')
    }
  }

  return { forced, handleReauthError }
}
