/**
 * User API Service module
 *
 * Handles admin operations on user accounts.
 */

import apiService from '@shared/services/api/apiService'
import type { User, UserListResponse, UserFormData } from '@shared/types'
import {
  USERS_LIST,
  USERS_CREATE,
  USERS_RETRIEVE,
  USERS_UPDATE,
  USERS_DELETE,
  USERS_RESET_PASSWORD,
  USERS_SET_PERMISSIONS,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

/**
 * Re-authentication for admin-privilege actions (#868): the signed-in admin's own
 * password, required when creating an admin, promoting a user to admin or changing
 * another admin's email.
 */
interface ReauthPayload {
  current_password?: string
}

export const userService = {
  /**
   * Get all users (admin only).
   * @param {number} page - Page number.
   * @param {number} perPage - Items per page.
   * @param {string} search - Search query.
   * @param {number} [_year] - Unused — users aren't year-scoped; kept to match EntityList's service shape.
   * @param {string} [sortBy] - Field to sort by (username, email, role, created_at).
   * @param {'asc'|'desc'} [sortOrder] - Sort direction.
   * @param {string} [role] - Filter to exactly this role.
   * @param {boolean} [isActive] - Filter to exactly this active state.
   * @returns {Promise<UserListResponse>} List of users and pagination.
   */
  getAllUsers: async (
    page = 1,
    perPage = 20,
    search = '',
    _year?: number,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
    role?: string,
    isActive?: boolean
  ): Promise<UserListResponse> => {
    const params = new URLSearchParams({ page: String(page), per_page: String(perPage) })
    if (search.trim()) params.set('search', search.trim())
    if (sortBy) params.set('sort_by', sortBy)
    if (sortOrder) params.set('sort_order', sortOrder)
    if (role) params.set('role', role)
    if (isActive !== undefined) params.set('is_active', String(isActive))

    const response = await apiService.get<UserListResponse>(`${USERS_LIST}?${params.toString()}`)
    return unwrapApiResponse<UserListResponse>(response)
  },

  /**
   * Get user by ID (admin only).
   * @param {number} id - User ID.
   * @returns {Promise<User>} User detail object.
   */
  getUserById: async (id: number): Promise<User> => {
    const response = await apiService.get<User>(USERS_RETRIEVE(id))
    return unwrapApiResponse<User>(response)
  },

  /**
   * Create user (admin only).
   * @param {UserFormData & ReauthPayload} data - Form data payload.
   * @returns {Promise<User>} Created user object.
   */
  createUser: async (data: UserFormData & ReauthPayload): Promise<User> => {
    const response = await apiService.post<User>(USERS_CREATE, data)
    return unwrapApiResponse<User>(response)
  },

  /**
   * Update user details (admin only).
   * @param {number} id - User ID.
   * @param {Partial<UserFormData> & { is_active?: boolean } & ReauthPayload} data - Update data payload.
   * @returns {Promise<User>} Updated user object.
   */
  updateUser: async (
    id: number,
    data: Partial<UserFormData> & { is_active?: boolean } & ReauthPayload
  ): Promise<User> => {
    const response = await apiService.put<User>(USERS_UPDATE(id), data)
    return unwrapApiResponse<User>(response)
  },

  /**
   * Delete user (admin only).
   * @param {number} id - User ID.
   * @param {string} [currentPassword] - The caller's current password; required to delete an admin (#991).
   * @returns {Promise<{ message: string }>} Success message.
   */
  deleteUser: async (id: number, currentPassword?: string): Promise<{ message: string }> => {
    const response = await apiService.delete<{ message: string }>(
      USERS_DELETE(id),
      currentPassword ? { data: { current_password: currentPassword } } : undefined
    )
    return unwrapApiResponse<{ message: string }>(response)
  },

  /**
   * Reset user password (admin only).
   * @param {number} id - User ID.
   * @param {string} password - New password.
   * @param {string} [currentPassword] - The signed-in admin's own password; required
   *   when the target is an admin (#868), omitted from the body otherwise.
   * @returns {Promise<{ message: string }>} Success message.
   */
  resetPassword: async (
    id: number,
    password: string,
    currentPassword?: string
  ): Promise<{ message: string }> => {
    const response = await apiService.post<{ message: string }>(USERS_RESET_PASSWORD(id), {
      password,
      ...(currentPassword ? { current_password: currentPassword } : {}),
    })
    return unwrapApiResponse<{ message: string }>(response)
  },

  /**
   * Set a user's granted feature permissions (admin only).
   *
   * Replaces the user's full grant set with exactly the given features —
   * not a per-feature grant/revoke call.
   * @param {number} id - User ID.
   * @param {string[]} features - The full target list of feature keys to grant.
   * @param {string} [currentPassword] - The caller's current password; required when the list grants anything new (#991).
   * @returns {Promise<{ message: string; permissions: string[] }>} Success message and the granted list.
   */
  setUserPermissions: async (
    id: number,
    features: string[],
    currentPassword?: string
  ): Promise<{ message: string; permissions: string[] }> => {
    const response = await apiService.put<{ message: string; permissions: string[] }>(
      USERS_SET_PERMISSIONS(id),
      { features, ...(currentPassword ? { current_password: currentPassword } : {}) }
    )
    return unwrapApiResponse<{ message: string; permissions: string[] }>(response)
  },
}

export default userService
