import { describe, it, expect } from 'vitest'
import { getTokenExpiry } from './getTokenExpiry'

/**
 * Builds an unsigned JWT-shaped string with the given claims.
 * @param claims - The payload claims.
 * @returns A `header.payload.signature` string.
 */
function makeJwt(claims: Record<string, unknown>): string {
  const encode = (value: unknown) =>
    btoa(JSON.stringify(value)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
  return `${encode({ alg: 'HS256', typ: 'JWT' })}.${encode(claims)}.signature`
}

describe('getTokenExpiry', () => {
  it('returns the exp claim in milliseconds', () => {
    expect(getTokenExpiry(makeJwt({ exp: 1_700_000_000 }))).toBe(1_700_000_000_000)
  })

  it('returns null for a token without exp', () => {
    expect(getTokenExpiry(makeJwt({ sub: '1' }))).toBeNull()
  })

  it('returns null for a malformed token', () => {
    expect(getTokenExpiry('not-a-jwt')).toBeNull()
    expect(getTokenExpiry('a.%%%.c')).toBeNull()
  })
})
