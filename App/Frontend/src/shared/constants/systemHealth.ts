/**
 * System health API endpoints (kept separate from api.ts, which is at the max-lines limit).
 */

export const SYSTEM_CAPABILITIES = '/api/system/capabilities' as const
export const PLATFORM_CLAMAV = '/api/platform/clamav' as const
export const PLATFORM_CLAMAV_START = '/api/platform/clamav/start' as const
export const PLATFORM_CLAMAV_RESTART = '/api/platform/clamav/restart' as const
