import { describe, it, expect } from 'vitest'
import { parseClaimQrPayload, buildClaimPath } from './parseClaimQrPayload'

const SECRET = 'e2e00000-0000-0000-0000-000000000001'

describe('parseClaimQrPayload', () => {
  it('parses the exact URL format the print-shop export encodes', () => {
    // Mirrors export_generators.py: f"{base_url}/kunde/{org_slug}/claim/{secret}?number={n}"
    expect(parseClaimQrPayload(`https://tombola.example.org/kunde/default/claim/${SECRET}?number=501`)).toEqual({
      orgSlug: 'default',
      secret: SECRET,
      number: 501,
    })
  })

  it('ignores the origin, since the public base URL differs per environment', () => {
    expect(parseClaimQrPayload(`http://localhost:5174/kunde/test-org/claim/${SECRET}?number=7`)).toEqual({
      orgSlug: 'test-org',
      secret: SECRET,
      number: 7,
    })
  })

  it('tolerates a base URL with a path prefix', () => {
    expect(parseClaimQrPayload(`https://host.example/app/kunde/test-org/claim/${SECRET}?number=7`)).toEqual({
      orgSlug: 'test-org',
      secret: SECRET,
      number: 7,
    })
  })

  it('returns a null number when the link has none or an invalid one', () => {
    expect(parseClaimQrPayload(`/kunde/test-org/claim/${SECRET}`)?.number).toBeNull()
    expect(parseClaimQrPayload(`/kunde/test-org/claim/${SECRET}?number=-3`)?.number).toBeNull()
  })

  it('accepts a bare claim_secret when a fallback org is known', () => {
    expect(parseClaimQrPayload(`  ${SECRET} `, 'test-org')).toEqual({
      orgSlug: 'test-org',
      secret: SECRET,
      number: null,
    })
    expect(parseClaimQrPayload(SECRET)).toBeNull()
  })

  it.each([
    '',
    'hello world',
    'https://evil.example.com/phish',
    `https://evil.example.com/kunde/test-org/claim/not-a-uuid`,
    `javascript:alert(1)//kunde/test-org/claim/${SECRET}`,
    `/kunde/../claim/${SECRET}`,
  ])('rejects %j', (raw) => {
    expect(parseClaimQrPayload(raw, 'test-org')).toBeNull()
  })
})

describe('buildClaimPath', () => {
  it('builds the ClaimScreen deep link with and without a number', () => {
    expect(buildClaimPath({ orgSlug: 'test-org', secret: SECRET, number: 7 })).toBe(
      `/kunde/test-org/claim/${SECRET}?number=7`
    )
    expect(buildClaimPath({ orgSlug: 'test-org', secret: SECRET, number: null })).toBe(
      `/kunde/test-org/claim/${SECRET}`
    )
  })
})
