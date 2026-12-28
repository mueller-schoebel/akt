import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const frontendDir = resolve(__dirname, '../../../..')
const nginx = readFileSync(resolve(frontendDir, 'nginx.conf'), 'utf8')
const snippet = readFileSync(resolve(frontendDir, 'nginx/security-headers.conf'), 'utf8')
const dockerfile = readFileSync(resolve(frontendDir, 'Dockerfile'), 'utf8')
const caddyfile = readFileSync(resolve(frontendDir, '../Caddyfile'), 'utf8')
// Read only: the customer PWA's nginx config (PP area) must hide the version banner too.
const pwaNginx = readFileSync(resolve(frontendDir, '../CustomerPWA/nginx.conf'), 'utf8')

const SNIPPET_PATH = '/etc/nginx/snippets/security-headers.conf'
const INCLUDE = `include ${SNIPPET_PATH};`

/**
 * Strips `#` comments so commented-out directives never satisfy an assertion.
 * @param text - Config file text.
 * @returns The text without comments.
 */
const stripComments = (text: string) => text.replace(/#[^\n]*/g, '')

/**
 * Returns every `location ... { ... }` block of the nginx config (no nested blocks in this file).
 * @param conf - The nginx config text.
 * @returns The location header plus body for each block.
 */
const locationBlocks = (conf: string) => [...stripComments(conf).matchAll(/location[^{]*\{[^}]*\}/g)].map((m) => m[0])

/**
 * Returns the `Permissions-Policy` value as a map of feature to allowlist, or null when absent.
 * @param text - Config text that contains the header.
 * @returns Feature name to allowlist (e.g. `camera` to `()`), or null.
 */
const permissionsPolicy = (text: string) => {
  const value = /Permissions-Policy "([^"]+)"/.exec(text)?.[1]
  if (!value) return null
  return Object.fromEntries(value.split(',').map((entry) => entry.trim().split('=') as [string, string]))
}

/** Powerful features neither app uses; both policies must deny them (F-12, #1013). */
const DENIED_FEATURES = ['microphone', 'geolocation', 'payment', 'usb', 'serial', 'hid', 'display-capture']

describe('nginx security headers (AT-348)', () => {
  it('sets CSP, nosniff and Referrer-Policy with `always` in the shared snippet', () => {
    const directives = stripComments(snippet)
    expect(directives).toMatch(/add_header Content-Security-Policy "default-src 'self';[^"]*frame-ancestors 'none'[^"]*" always;/)
    expect(directives).toContain('add_header X-Content-Type-Options "nosniff" always;')
    expect(directives).toContain('add_header Referrer-Policy "strict-origin-when-cross-origin" always;')
  })

  it('includes the snippet at server level', () => {
    const serverLevel = stripComments(nginx).replace(/location[^{]*\{[^}]*\}/g, '')
    expect(serverLevel).toContain(INCLUDE)
  })

  it('re-includes the snippet in every location that sets its own add_header (inheritance trap)', () => {
    const blocks = locationBlocks(nginx)
    expect(blocks.length).toBeGreaterThan(0)
    for (const block of blocks.filter((b) => b.includes('add_header'))) {
      expect(block, block.split('{')[0]).toContain(INCLUDE)
    }
  })

  it('denies powerful browser features with Permissions-Policy, camera included (F-12)', () => {
    const directives = stripComments(snippet)
    expect(directives).toMatch(/add_header Permissions-Policy "[^"]+" always;/)
    const policy = permissionsPolicy(directives)
    for (const feature of [...DENIED_FEATURES, 'camera']) expect(policy?.[feature], feature).toBe('()')
  })

  it('hides the nginx version banner in the admin and the PWA server (F-12)', () => {
    for (const conf of [nginx, pwaNginx]) {
      const serverLevel = stripComments(conf).replace(/location[^{]*\{[^}]*\}/g, '')
      expect(serverLevel).toMatch(/^\s*server_tokens off;$/m)
    }
  })

  it('turns off the nginx access log in the admin and the PWA server (#1119)', () => {
    for (const conf of [nginx, pwaNginx]) {
      const serverLevel = stripComments(conf).replace(/location[^{]*\{[^}]*\}/g, '')
      expect(serverLevel).toMatch(/^\s*access_log off;$/m)
      expect(locationBlocks(conf).some((block) => block.includes('access_log'))).toBe(false)
    }
  })

  it('ships the snippet in the image at the included path', () => {
    expect(dockerfile).toContain(`COPY App/Frontend/nginx/security-headers.conf ${SNIPPET_PATH}`)
  })
})

describe('Caddy security headers (AT-348)', () => {
  const caddy = stripComments(caddyfile)
  const snippetBlock = caddy.split('(security_headers) {')[1]?.split('\n}\n')[0] ?? ''
  const siteBlock = caddy.split('{$SITE_ADDRESS} {')[1]?.split('{$LEGACY_ADDRESS')[0] ?? ''
  const legacyBlock = caddy.split('{$LEGACY_ADDRESS')[1] ?? ''

  it('sends HSTS for at least a year where TLS terminates', () => {
    const maxAge = Number(/Strict-Transport-Security "max-age=(\d+)/.exec(snippetBlock)?.[1] ?? 0)
    expect(maxAge).toBeGreaterThanOrEqual(31536000)
  })

  it('covers subdomains with HSTS but does not opt into the preload list (#1013)', () => {
    const hsts = /Strict-Transport-Security "([^"]*)"/.exec(snippetBlock)?.[1] ?? ''
    expect(hsts).toContain('includeSubDomains')
    expect(hsts).not.toContain('preload')
  })

  it('sends nosniff and Referrer-Policy, deferred so they replace upstream copies', () => {
    expect(snippetBlock).toContain('X-Content-Type-Options "nosniff"')
    expect(snippetBlock).toContain('Referrer-Policy "strict-origin-when-cross-origin"')
    expect(snippetBlock).toMatch(/header \{\s*defer/)
  })

  it('imports the headers at site level of both the main and the legacy site', () => {
    // Site level, not inside one `handle`, so /kunde/* and /api/* get them too.
    expect(siteBlock).toMatch(/^\timport security_headers$/m)
    expect(legacyBlock).toMatch(/^\timport security_headers$/m)
  })

  it('gives the customer PWA a Permissions-Policy that keeps the camera for its QR scanner (F-12)', () => {
    const pwaBlock = siteBlock.split('handle_path /kunde/* {')[1]?.split('reverse_proxy')[0] ?? ''
    expect(pwaBlock).toMatch(/header \{\s*defer/)
    const policy = permissionsPolicy(pwaBlock)
    expect(policy?.camera).toBe('(self)')
    for (const feature of DENIED_FEATURES) expect(policy?.[feature], feature).toBe('()')
  })

  it('sets Permissions-Policy only per route, never site-wide (one source per response)', () => {
    // A site-level deferred copy would replace the admin app's stricter nginx value.
    expect(snippetBlock).not.toContain('Permissions-Policy')
  })

  it('gives the JSON API a deny-all CSP', () => {
    const apiBlock = siteBlock.split('handle /api/* {')[1]?.split('reverse_proxy')[0] ?? ''
    expect(apiBlock).toContain(`Content-Security-Policy "default-src 'none'; frame-ancestors 'none'"`)
  })
})
