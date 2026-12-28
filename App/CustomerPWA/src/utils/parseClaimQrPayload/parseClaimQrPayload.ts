/**
 * Parses the content of a printed ticket QR code, or a manually-entered
 * code, into the parts of a claim deep link (HAP-48).
 *
 * The print-shop export (HAP-25) encodes
 * `<PUBLIC_APP_BASE_URL>/kunde/<org_slug>/claim/<claim_secret>?number=<n>`.
 * The base URL differs per environment, so the origin is ignored and only
 * the path shape is matched. Callers must build their own internal route
 * from the returned parts, never navigate to the raw scanned string — a
 * QR code is untrusted input and could otherwise act as an open redirect.
 */

import { isValidWinningNumber } from '../isValidWinningNumber'

/** The claim deep-link parts extracted from a QR payload. */
export interface ClaimQrPayload {
  orgSlug: string
  secret: string
  number: number | null
}

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
// Anchored at the end only: a PUBLIC_APP_BASE_URL with a path prefix
// (e.g. `https://host/app`) still yields a recognizable claim link.
const CLAIM_PATH_PATTERN = /\/kunde\/([a-z0-9][a-z0-9-]*)\/claim\/([^/]+)\/?$/i

/**
 * Parses a raw QR/code string into claim deep-link parts.
 * @param raw - The scanned QR content or manually-entered text: a full claim URL, a claim path, or a bare claim_secret UUID.
 * @param fallbackOrgSlug - Org to use when `raw` is a bare UUID that carries no org of its own.
 * @returns The parsed parts, or `null` if `raw` isn't a recognizable claim code.
 */
export function parseClaimQrPayload(raw: string, fallbackOrgSlug?: string): ClaimQrPayload | null {
  const trimmed = raw.trim()
  if (!trimmed) return null

  if (UUID_PATTERN.test(trimmed)) {
    return fallbackOrgSlug ? { orgSlug: fallbackOrgSlug, secret: trimmed, number: null } : null
  }

  let url: URL
  try {
    // A path-only string resolves against a dummy base; a full URL keeps its own.
    url = new URL(trimmed, 'https://placeholder.invalid')
  } catch {
    return null
  }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') return null

  const match = CLAIM_PATH_PATTERN.exec(url.pathname)
  if (!match) return null

  const secret = decodeURIComponent(match[2])
  if (!UUID_PATTERN.test(secret)) return null

  const numberParam = url.searchParams.get('number')
  const parsedNumber = numberParam === null ? NaN : Number(numberParam)

  return {
    orgSlug: match[1],
    secret,
    number: isValidWinningNumber(parsedNumber) ? parsedNumber : null,
  }
}

/**
 * Builds the internal ClaimScreen route for parsed claim parts.
 * @param payload - Parts returned by {@link parseClaimQrPayload}.
 * @returns A same-origin path safe to pass to `navigate()`.
 */
export function buildClaimPath(payload: ClaimQrPayload): string {
  const path = `/kunde/${encodeURIComponent(payload.orgSlug)}/claim/${encodeURIComponent(payload.secret)}`
  return payload.number === null ? path : `${path}?number=${payload.number}`
}
