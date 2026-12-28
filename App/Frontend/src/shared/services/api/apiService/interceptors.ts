import type { AxiosError, AxiosInstance, AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { ApiError } from '@shared/types'
import type { ApiResponse } from '@shared/types'
import { getEnvConfig } from '@shared/utils'
import { clearAccessToken, getAccessToken } from '@shared/services/auth/tokenStoreService'
import { isNoRefreshPath, isSessionDead, refreshAccessToken } from './tokenRefresh'
import i18n from '@shared/i18n/i18n'

/**
 * Sets up request interceptors to inject the in-memory Bearer access token.
 * @param {AxiosInstance} api - The Axios instance to configure.
 */
export function setupRequestInterceptor(api: AxiosInstance): void {
  api.interceptors.request.use(
    (config) => {
      const token = getAccessToken()
      if (token && !config.headers.Authorization) {
        config.headers.Authorization = `Bearer ${token}`
      }
      return config
    },
    (error) => Promise.reject(error)
  )
}

/**
 * Reads a Blob as text via FileReader, which (unlike `Blob.text()`) every
 * supported runtime implements, including the jsdom test environment.
 * @param {Blob} blob - The Blob to read.
 * @returns {Promise<string>} The Blob's content as text.
 */
function readBlobAsText(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = function () {
      resolve(String(reader.result))
    }
    reader.onerror = function () {
      reject(reader.error)
    }
    reader.readAsText(blob)
  })
}

/** Request config flagged once a refresh-and-replay was attempted for it. */
type RetriableConfig = InternalAxiosRequestConfig & { _retry?: boolean }

/**
 * Clears the in-memory session and notifies the app that the user is logged out.
 * @param {() => (() => void) | null} getOnUnauthorized - Getter for the unauthorized callback.
 */
function endSession(getOnUnauthorized: () => (() => void) | null): void {
  clearAccessToken()

  // Invoke callback instead of direct navigation to avoid full page reload
  getOnUnauthorized()?.()
}

/**
 * A 401 with this error code means a submitted password was wrong (e.g. the
 * `current_password` of `PUT /api/auth/profile`), not that the session is dead:
 * refreshing and replaying would only spend a second attempt of the re-auth rate limit.
 */
const WRONG_PASSWORD_ERROR_CODE = 'auth.invalid_credentials'

/**
 * Whether a failed response should trigger a token refresh + retry.
 * @param {AxiosError} error - The failed response's error.
 * @returns {boolean} True for a first-time 401 on a non-auth endpoint that is not a wrong-password answer.
 */
function shouldRefresh(error: AxiosError): boolean {
  const originalRequest = error.config as RetriableConfig | undefined
  const errorCode = (error.response?.data as { error_code?: string } | undefined)?.error_code
  return (
    error.response?.status === 401 &&
    !!originalRequest &&
    !originalRequest._retry &&
    !isNoRefreshPath(originalRequest.url) &&
    errorCode !== WRONG_PASSWORD_ERROR_CODE
  )
}

/**
 * Refreshes the access token and replays the failed request. Ends the session when the
 * refresh proves the session is over; on a transient refresh failure it resolves to
 * `undefined` so the caller falls through to the original 401.
 * @param {AxiosInstance} api - The Axios instance to replay the request on.
 * @param {AxiosError} error - The original 401 error.
 * @param {() => (() => void) | null} getOnUnauthorized - Getter for the unauthorized callback.
 * @returns {Promise<AxiosResponse | undefined>} The replayed response, or undefined if it could not be replayed.
 * @throws {ApiError} When the replayed request itself fails.
 */
async function refreshAndRetry(
  api: AxiosInstance,
  error: AxiosError,
  getOnUnauthorized: () => (() => void) | null
): Promise<AxiosResponse | undefined> {
  const originalRequest = error.config as RetriableConfig
  originalRequest._retry = true

  try {
    const newAccessToken = await refreshAccessToken(getEnvConfig().apiBaseUrl)
    originalRequest.headers.Authorization = `Bearer ${newAccessToken}`
    return await api(originalRequest)
  } catch (refreshError) {
    // A replayed request failing for its own reason is a normal API error.
    if (refreshError instanceof ApiError) {
      throw refreshError
    }
    if (isSessionDead(refreshError)) {
      endSession(getOnUnauthorized)
    }
    // Transient refresh failure (network/5xx): keep the session.
    return undefined
  }
}

/**
 * Blob requests (file downloads) receive their JSON error body as a Blob;
 * parse it so the error_code still reaches translateApiError.
 * @param {AxiosError} error - The failed response's error; its `response.data` is replaced in place.
 */
async function parseBlobErrorBody(error: AxiosError): Promise<void> {
  const rawData = error.response?.data
  if (rawData instanceof Blob && error.response) {
    try {
      error.response.data = JSON.parse(await readBlobAsText(rawData))
    } catch {
      // Not valid JSON — fall through with the generic status-based error.
    }
  }
}

/**
 * Converts an Axios error into the app's `ApiError`.
 * @param {AxiosError} error - The failed response's error.
 * @returns {ApiError} The normalized error.
 */
function toApiError(error: AxiosError): ApiError {
  const data = error.response?.data as { error?: string; message?: string; error_code?: string } | undefined
  const message = data?.error || data?.message || error.message || i18n.t('errors.network_error')
  const code = error.response?.status?.toString() || 'UNKNOWN'
  return new ApiError(message, code, data, data?.error_code)
}

/**
 * Sets up response interceptors to handle automatic token refresh on 401 unauthorized errors.
 * @param {AxiosInstance} api - The Axios instance to configure.
 * @param {() => (() => void) | null} getOnUnauthorized - Getter function to access the unauthorized callback dynamically.
 */
export function setupResponseInterceptor(
  api: AxiosInstance,
  getOnUnauthorized: () => (() => void) | null
): void {
  api.interceptors.response.use(
    (response: AxiosResponse<ApiResponse<unknown>>) => response,
    async (error: AxiosError) => {
      if (shouldRefresh(error)) {
        const replayed = await refreshAndRetry(api, error, getOnUnauthorized)
        if (replayed) {
          return replayed
        }
      }

      await parseBlobErrorBody(error)
      return Promise.reject(toApiError(error))
    }
  )
}
