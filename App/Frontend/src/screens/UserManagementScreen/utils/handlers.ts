/**
 * User management handlers for create, edit, delete operations
 */

import type { TFunction } from 'i18next'
import type { UserFormData } from '@shared/types'
import { userService } from '@shared/services/user/userService'
import { translateApiError } from '@shared/utils'

/**
 * Get a translated error message for a failed user-management operation.
 *
 * Backend errors carry a stable `error_code` (e.g. "user.username_exists") that is mapped to a
 * translated message; unmapped errors fall back to the provided default.
 * @param err - Error object caught from a user-service call.
 * @param t - Translation function.
 * @param defaultKey - Default i18n key used when the error isn't a recognized ApiError.
 * @param defaultText - Default fallback text for the default key.
 * @returns Translated error message.
 */
export const getErrorMessage = (
  err: unknown,
  t: TFunction,
  defaultKey: string,
  defaultText: string
): string => translateApiError(err, t(defaultKey, defaultText))

/**
 * Handler for user creation
 * @param values - Form data for new user
 * @param onSuccess - Success callback
 */
export const createUserHandler = async (values: UserFormData, onSuccess: () => void): Promise<void> => {
  await userService.createUser(values)
  onSuccess()
}

/**
 * Handler for user edit
 * @param values - Updated user data
 * @param userId - User ID to update
 * @param onSuccess - Success callback
 */
export const editUserHandler = async (values: Partial<UserFormData>, userId: number, onSuccess: () => void): Promise<void> => {
  await userService.updateUser(userId, values)
  onSuccess()
}

/**
 * Handler for password reset
 * @param password - New password
 * @param userId - User ID to reset password for
 * @param onSuccess - Success callback
 */
export const resetPasswordHandler = async (password: string, userId: number, onSuccess: () => void): Promise<void> => {
  await userService.resetPassword(userId, password)
  onSuccess()
}

/**
 * Handler for user deletion
 * @param userId - User ID to delete
 * @param onSuccess - Success callback
 */
export const deleteUserHandler = async (userId: number, onSuccess: () => void): Promise<void> => {
  await userService.deleteUser(userId)
  onSuccess()
}
