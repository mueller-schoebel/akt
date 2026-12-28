/**
 * Central API Service module
 *
 * Provides HTTP client with authentication, token refresh, and error handling.
 * Automatically injects the in-memory Bearer access token and handles 401 unauthorized
 * responses by refreshing tokens or logging out users.
 */

import axios from 'axios'
import type { AxiosInstance, AxiosRequestConfig } from 'axios'
import type { ApiResponse } from '@shared/types'
import { getEnvConfig, getFilenameFromContentDisposition } from '@shared/utils'
import { setupRequestInterceptor, setupResponseInterceptor } from './interceptors'

/**
 * HTTP Client service with built-in authentication and token refresh.
 *
 * Wraps axios with interceptors for:
 * - Automatically adding Bearer token to requests
 * - Refreshing expired tokens (401) without user interaction
 * - Standardized error handling and formatting
 */
class ApiService {
  private api: AxiosInstance
  private onUnauthorized: (() => void) | null = null

  /**
   * Initialize the API service with configured axios instance.
   *
   * Sets up request/response interceptors for token management and error handling.
   */
  constructor() {
    const config = getEnvConfig()

    this.api = axios.create({
      baseURL: config.apiBaseUrl,
      timeout: config.apiTimeout,
      // Send/receive the HttpOnly refresh cookie (needed cross-origin in dev: :5173 -> :5000).
      withCredentials: true,
      headers: {
        'Content-Type': 'application/json',
      },
    })

    setupRequestInterceptor(this.api)
    setupResponseInterceptor(this.api, () => this.onUnauthorized)
  }

  /**
   * Register callback for handling unauthorized access (401) after failed token refresh.
   *
   * Allows auth context to end the session locally (no `POST /logout`, #1039) without a full page reload.
   * @param {() => void} callback - Function to invoke when user is unauthorized
   * @example
   * ```typescript
   * apiService.setUnauthorizedCallback(() => {
   *   endSessionLocally(true); // clears the in-memory session only
   * });
   * ```
   */
  setUnauthorizedCallback(callback: () => void) {
    this.onUnauthorized = callback
  }

  /**
   * Perform GET request with automatic token and standardized response unwrapping.
   * @template T - Type of data in response
   * @param {string} url - Request URL path (relative to baseURL)
   * @param {AxiosRequestConfig} [config] - Optional request configuration
   * @returns {Promise<ApiResponse<T>>} Unwrapped API response with data, message, success flag, and timestamp
   * @throws {ApiError} If request fails or returns error status
   * @example
   * ```typescript
   * const response = await apiService.get<User>('/api/users/me');
   * console.log(response.data); // User object
   * ```
   */
  async get<T>(url: string, config?: AxiosRequestConfig): Promise<ApiResponse<T>> {
    const response = await this.api.get<ApiResponse<T>>(url, config)
    return response.data
  }

  /**
   * Perform GET request for a binary file (image, xlsx, zip) with automatic token handling.
   *
   * Unlike {@link get}, the body isn't unwrapped as JSON: the raw Blob and the
   * server-suggested filename (from `Content-Disposition`) are returned.
   * @param {string} url - Request URL path (relative to baseURL)
   * @param {AxiosRequestConfig} [config] - Optional request configuration (e.g. `params`)
   * @returns {Promise<{ blob: Blob; filename: string | null }>} The file and its suggested name
   * @throws {ApiError} If the request fails; a JSON error body is parsed for its `error_code`
   */
  async getBlob(
    url: string,
    config?: AxiosRequestConfig
  ): Promise<{ blob: Blob; filename: string | null }> {
    const response = await this.api.get<Blob>(url, { ...config, responseType: 'blob' })
    const disposition = response.headers['content-disposition']
    return {
      blob: response.data,
      filename: getFilenameFromContentDisposition(
        typeof disposition === 'string' ? disposition : undefined
      ),
    }
  }

  /**
   * Perform POST request with automatic token and standardized response unwrapping.
   * @template T - Type of data returned in response
   * @template D - Type of request body data
   * @param {string} url - Request URL path
   * @param {D} data - Request body data
   * @param {AxiosRequestConfig} [config] - Optional request configuration
   * @returns {Promise<ApiResponse<T>>} Unwrapped API response
   * @throws {ApiError} If request fails or returns error status
   * @example
   * ```typescript
   * const created = await apiService.post<User, UserFormData>('/api/users', formData);
   * ```
   */
  async post<T, D = unknown>(
    url: string,
    data: D,
    config?: AxiosRequestConfig
  ): Promise<ApiResponse<T>> {
    const response = await this.api.post<ApiResponse<T>>(url, data, config)
    return response.data
  }

  /**
   * Perform PUT request with automatic token and standardized response unwrapping.
   * @template T - Type of data returned in response
   * @template D - Type of request body data
   * @param {string} url - Request URL path
   * @param {D} data - Request body data
   * @param {AxiosRequestConfig} [config] - Optional request configuration
   * @returns {Promise<ApiResponse<T>>} Unwrapped API response
   * @throws {ApiError} If request fails or returns error status
   * @example
   * ```typescript
   * const updated = await apiService.put<User, Partial<UserFormData>>('/api/users/1', { name: 'New Name' });
   * ```
   */
  async put<T, D = unknown>(
    url: string,
    data: D,
    config?: AxiosRequestConfig
  ): Promise<ApiResponse<T>> {
    const response = await this.api.put<ApiResponse<T>>(url, data, config)
    return response.data
  }

  /**
   * Perform PATCH request with automatic token and standardized response unwrapping.
   * @template T - Type of data returned in response
   * @template D - Type of request body data
   * @param {string} url - Request URL path
   * @param {D} data - Request body data (partial updates)
   * @param {AxiosRequestConfig} [config] - Optional request configuration
   * @returns {Promise<ApiResponse<T>>} Unwrapped API response
   * @throws {ApiError} If request fails or returns error status
   * @example
   * ```typescript
   * const patched = await apiService.patch<User, Partial<UserFormData>>('/api/users/1', { email: 'new@example.com' });
   * ```
   */
  async patch<T, D = unknown>(
    url: string,
    data: D,
    config?: AxiosRequestConfig
  ): Promise<ApiResponse<T>> {
    const response = await this.api.patch<ApiResponse<T>>(url, data, config)
    return response.data
  }

  /**
   * Perform DELETE request with automatic token and standardized response unwrapping.
   * @template T - Type of data returned in response (often void)
   * @param {string} url - Request URL path
   * @param {AxiosRequestConfig} [config] - Optional request configuration
   * @returns {Promise<ApiResponse<T>>} Unwrapped API response
   * @throws {ApiError} If request fails or returns error status
   * @example
   * ```typescript
   * await apiService.delete('/api/users/1');
   * ```
   */
  async delete<T>(url: string, config?: AxiosRequestConfig): Promise<ApiResponse<T>> {
    const response = await this.api.delete<ApiResponse<T>>(url, config)
    return response.data
  }
}

export const apiService = new ApiService()
export default apiService
