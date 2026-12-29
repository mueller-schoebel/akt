import { resolve } from 'node:path'
import { describe, expect, it, vi } from 'vitest'
import { KILL_SWITCH_SW, serviceWorkerPlugin } from '../../../../vite-plugins/serviceWorker'

const publicDir = resolve(__dirname, '../../../../public')

/**
 * Runs the plugin's generateBundle hook on a fake bundle.
 * @param killSwitch - Plugin flag.
 * @returns The resulting sw.js code.
 */
const run = (killSwitch: boolean) => {
  const sw = { type: 'chunk', imports: [], code: 'BODY' }
  const bundle = {
    'sw.js': sw,
    'index.html': { type: 'asset' },
    'assets/index-a1.js': { type: 'chunk' },
  }
  const plugin = serviceWorkerPlugin({ publicDir, killSwitch })
  const hook = plugin.generateBundle as (this: unknown, o: unknown, b: unknown) => void
  const emitFile = vi.fn()
  hook.call({ error: vi.fn(), emitFile }, {}, bundle)
  expect(emitFile).toHaveBeenCalledWith({ type: 'asset', fileName: 'sw-kill.js', source: KILL_SWITCH_SW })
  return sw.code
}

describe('serviceWorkerPlugin (AT-287)', () => {
  it('only runs in builds', () => {
    expect(serviceWorkerPlugin({ publicDir, killSwitch: false }).apply).toBe('build')
  })

  it('injects the precache list and a version derived from it', () => {
    const code = run(false)
    expect(code).toContain('"/assets/index-a1.js"')
    expect(code).toContain('"/offline.html"')
    expect(code).not.toContain('index.html"')
    expect(code).toMatch(/__SW_VERSION__="[0-9a-f]{12}"/)
    expect(code.endsWith('BODY')).toBe(true)
  })

  it('kill switch replaces the worker with a self-unregistering one', () => {
    expect(run(true)).toBe(KILL_SWITCH_SW)
    expect(KILL_SWITCH_SW).toContain('registration.unregister()')
    expect(KILL_SWITCH_SW).toContain('caches.delete')
  })
})
