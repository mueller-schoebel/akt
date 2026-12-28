/**
 * Safely unwraps an ApiResponse<T> envelope to extract T.
 *
 * Handles both the `{ data, success }` envelope shape and already-unwrapped
 * responses, so callers don't need to know which shape a given endpoint
 * returns (AT-205 — replaces the 9 near-identical local `castResponse`/
 * `unwrapResponse` helpers that used to be copied into each service file).
 * @template T - The type to extract
 * @param response - Raw API response
 * @returns Unwrapped data
 */
export const unwrapApiResponse = <T>(response: unknown): T => {
  const apiResp = response as Record<string, unknown> | undefined
  if (apiResp && 'data' in apiResp && 'success' in apiResp) {
    return apiResp.data as T
  }
  return response as T
}
