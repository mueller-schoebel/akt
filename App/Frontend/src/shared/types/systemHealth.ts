/**
 * System health types for the Adventskalender Tombola frontend.
 *
 * Types for the app's runtime capabilities (e.g. whether logo uploads can be
 * virus-scanned) and the Super Admin ClamAV status/control endpoints.
 */

/**
 * Coarse ClamAV availability state as reported by the backend.
 */
export type ClamavState = 'ok' | 'starting' | 'down' | 'unknown'

/**
 * Diagnosed reason why ClamAV is not `ok`, or `null` when there is nothing to report.
 */
export type ClamavReason =
  | 'container_missing'
  | 'container_stopped'
  | 'unhealthy'
  | 'scanner_unreachable'
  | 'docker_unavailable'
  | null

/**
 * ClamAV status with its diagnosed reason (Super Admin endpoints).
 */
export interface ClamavStatus {
  state: ClamavState
  reason: ClamavReason
}

/**
 * What the app can currently do, as reported by `GET /api/system/capabilities`.
 */
export interface SystemCapabilities {
  logo_upload: boolean
}
