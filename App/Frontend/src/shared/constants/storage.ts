export const LS_KEY_CURRENT_YEAR = 'aktuelles_jahr' as const

/**
 * `localStorage` keys that older releases used to persist the session (access
 * token, refresh token, cached user profile). Since AT-285 the access token
 * lives only in memory and the refresh token in an HttpOnly cookie, so these
 * are never written anymore — they are only removed once on app start.
 */
export const LS_KEYS_LEGACY_AUTH = ['access_token', 'refresh_token', 'user'] as const

export const LS_KEYS_ALL = [LS_KEY_CURRENT_YEAR] as const
