import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { colors } from '@shared/styles/tokens/colors'

const publicDir = resolve(__dirname, '../../../../public')
const manifest = JSON.parse(readFileSync(resolve(publicDir, 'manifest.webmanifest'), 'utf8'))
const html = readFileSync(resolve(__dirname, '../../../../index.html'), 'utf8')
// The CSP lives in a snippet included by nginx.conf (AT-348): check both together.
const nginx = ['nginx.conf', 'nginx/security-headers.conf']
  .map((file) => readFileSync(resolve(__dirname, '../../../..', file), 'utf8'))
  .join('\n')

/**
 * Reads width/height from a PNG's IHDR chunk.
 * @param file - File name inside public/.
 * @returns The pixel dimensions.
 */
const pngSize = (file: string) => {
  const buf = readFileSync(resolve(publicDir, file))
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) }
}

describe('public/manifest.webmanifest (AT-286)', () => {
  it('has the fields Chrome needs for installability', () => {
    expect(manifest.name).toBeTruthy()
    expect(manifest.short_name).toBeTruthy()
    expect(manifest.short_name.length).toBeLessThanOrEqual(12)
    expect(manifest.display).toBe('standalone')
    expect(manifest.start_url).toBe('/')
    expect(manifest.scope).toBe('/')
  })

  it('uses literal hex colours equal to the light-palette tokens (no drift)', () => {
    expect(manifest.theme_color).toBe(colors.primary)
    expect(manifest.background_color).toBe(colors.background)
  })

  it('declares 192/512 icons for both any and maskable purposes', () => {
    for (const purpose of ['any', 'maskable']) {
      for (const size of [192, 512]) {
        const icon = manifest.icons.find(
          (i: { sizes: string; purpose: string }) =>
            i.sizes === `${size}x${size}` && i.purpose === purpose
        )
        expect(icon, `${purpose} ${size}`).toBeDefined()
        expect(icon.type).toBe('image/png')
      }
    }
  })

  it('points every icon at an existing file with the declared dimensions', () => {
    for (const icon of manifest.icons as { src: string; sizes: string }[]) {
      const file = icon.src.replace(/^\//, '')
      expect(existsSync(resolve(publicDir, file)), file).toBe(true)
      const [w, h] = icon.sizes.split('x').map(Number)
      expect(pngSize(file)).toEqual({ width: w, height: h })
    }
  })

  it('ships a 180px apple-touch-icon', () => {
    expect(pngSize('apple-touch-icon.png')).toEqual({ width: 180, height: 180 })
  })
})

describe('index.html and nginx wiring', () => {
  it('links the manifest and the iOS meta tags', () => {
    expect(html).toContain('<link rel="manifest" href="/manifest.webmanifest" />')
    expect(html).toContain('rel="apple-touch-icon"')
    expect(html).toContain('name="apple-mobile-web-app-capable"')
    expect(html).toContain('name="mobile-web-app-capable"')
    expect(html).toContain('name="apple-mobile-web-app-title"')
  })

  it('does not hard-code a static theme-color (set at runtime by theme-init.js/ThemeProvider)', () => {
    expect(html).not.toMatch(/<meta[^>]+name="theme-color"/)
  })

  it('serves the manifest with its media type and allows it in the CSP', () => {
    expect(nginx).toContain('application/manifest+json')
    expect(nginx).toContain("manifest-src 'self'")
  })

  it('serves the service worker uncached and allows it in the CSP (AT-287)', () => {
    expect(nginx).toMatch(/location = \/sw\.js \{[^}]*Cache-Control "no-cache"/)
    expect(nginx).toContain("worker-src 'self'")
    // The worker is registered from app code, never inline in index.html (CSP script-src 'self').
    expect(html).not.toContain('serviceWorker')
    // sw.js is a build output, not a static public file.
    expect(existsSync(resolve(publicDir, 'sw.js'))).toBe(false)
    expect(existsSync(resolve(publicDir, 'offline.html'))).toBe(true)
  })
})
