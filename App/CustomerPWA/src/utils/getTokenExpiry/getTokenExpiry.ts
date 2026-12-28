/**
 * Reads the `exp` claim from a JWT so `useAuthToken` can refresh the session
 * shortly before its in-memory access token expires (#996).
 *
 * The signature is deliberately not verified — the backend does that; this
 * only decides when the client should stop using the token.
 * @param token - The JWT access token.
 * @returns The expiry as epoch milliseconds, or null if the token is malformed or has no `exp`.
 */
export function getTokenExpiry(token: string): number | null {
  const payload = token.split('.')[1]
  if (!payload) return null
  try {
    const base64 = payload.replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=')
    const claims = JSON.parse(atob(padded)) as { exp?: unknown }
    return typeof claims.exp === 'number' ? claims.exp * 1000 : null
  } catch {
    return null
  }
}
