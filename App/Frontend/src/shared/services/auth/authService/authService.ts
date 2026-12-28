import apiService from '@shared/services/api/apiService'
import {
  AUTH_LOGIN,
  AUTH_LOGOUT,
  AUTH_REGISTER,
  AUTH_PROFILE,
  AUTH_PROFILE_UPDATE,
} from '@shared/constants/api'
import type {
  LoginCredentials,
  RegisterData,
  Principal,
  ProfileUpdateData,
  ProfileUpdateResponse,
} from '@shared/types/auth'
import { getEnvConfig, unwrapApiResponse } from '@shared/utils'
import { refreshAccessToken } from '@shared/services/api/apiService/tokenRefresh'
import { csrfHeaders } from '@shared/services/auth/csrfTokenService'

interface LoginResponse {
  access_token: string
  // A `Principal`, not a plain `User`: an org_slug-less login authenticates
  // a SuperAdminPrincipal instead (see LoginCredentials.org_slug).
  user: Principal
}

export const authService = {
  /**
   * Log in user with credentials.
   * @param credentials - User credentials.
   * @returns Promise resolving to tokens and user details.
   */
  login: async (credentials: LoginCredentials): Promise<LoginResponse> => {
    const response = await apiService.post(AUTH_LOGIN, credentials)
    return unwrapApiResponse<LoginResponse>(response)
  },

  /**
   * Register a new user.
   * @param data - Registration fields.
   * @returns Promise resolving when complete.
   */
  register: async (data: RegisterData): Promise<void> => {
    await apiService.post(AUTH_REGISTER, data)
  },

  /**
   * Log out: the server revokes the refresh cookie's token (CSRF-checked via the
   * double-submit header), the access token if one is in memory, and deletes the cookie.
   * @returns Promise resolving when complete.
   */
  logout: async (): Promise<void> => {
    await apiService.post(AUTH_LOGOUT, {}, { headers: csrfHeaders() })
  },

  /**
   * Refresh the access token using the HttpOnly refresh cookie (rotated server-side).
   * Shares the single-flight/cross-tab-locked implementation the 401 interceptor uses.
   * @returns Promise resolving to the new access token.
   */
  refreshToken: async (): Promise<string> => {
    return refreshAccessToken(getEnvConfig().apiBaseUrl)
  },

  /**
   * Fetch the current authenticated user's profile from the server.
   * @returns Promise resolving to the current principal.
   */
  getProfile: async (): Promise<Principal> => {
    const response = await apiService.get<{ user: Principal }>(AUTH_PROFILE)
    const unwrapped = unwrapApiResponse<{ user: Principal }>(response)
    return unwrapped.user
  },

  /**
   * Change the current user's own email and/or password; requires the current password.
   * @param data - The current password plus the changed field(s).
   * @returns Promise resolving to the updated user and, after a password change, the new access token.
   */
  updateProfile: async (data: ProfileUpdateData): Promise<ProfileUpdateResponse> => {
    const response = await apiService.put<ProfileUpdateResponse>(AUTH_PROFILE_UPDATE, data)
    return unwrapApiResponse<ProfileUpdateResponse>(response)
  },
}

export default authService
