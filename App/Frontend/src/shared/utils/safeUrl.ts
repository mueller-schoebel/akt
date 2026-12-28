/**
 * Link targets for user-entered URLs (audit F-15).
 *
 * The backend only stores http(s) URLs for donor websites, but rows saved
 * before that check may hold anything. Only the result of this helper may be
 * used as an `href`; everything else is shown as plain text.
 */

const SAFE_PROTOCOLS = new Set(['http:', 'https:'])

/**
 * Returns the URL as a link target if it is an absolute http(s) URL.
 * @param value - The stored URL (may be empty, null or undefined)
 * @returns The trimmed URL for an `href`, or undefined if it must not be linked
 */
export const getSafeHttpUrl = (value: string | null | undefined): string | undefined => {
  if (!value) return undefined
  try {
    const trimmed = value.trim()
    return SAFE_PROTOCOLS.has(new URL(trimmed).protocol) ? trimmed : undefined
  } catch {
    return undefined
  }
}
