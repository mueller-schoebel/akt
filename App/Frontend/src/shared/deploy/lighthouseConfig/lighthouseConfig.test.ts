import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * Pins the Lighthouse CI measurement method (AT-375 / #872). The score thresholds must not be
 * lowered, and the audit must aggregate several runs by median instead of the optimistic
 * best-run default, so a single lucky run cannot turn the gate green.
 */
const frontendDir = resolve(__dirname, '../../../..')
const config = JSON.parse(readFileSync(resolve(frontendDir, '.lighthouserc.json'), 'utf8')) as {
  ci: {
    collect: { numberOfRuns: number; startServerReadyPattern: string }
    upload: { target: string }
    assert: { assertions: Record<string, [string, { minScore: number; aggregationMethod?: string }]> }
  }
}

describe('lighthouse CI measurement', () => {
  it('keeps the category thresholds unchanged', () => {
    const { assertions } = config.ci.assert
    expect(assertions['categories:performance']?.[1].minScore).toBe(0.85)
    expect(assertions['categories:accessibility']?.[1].minScore).toBe(0.85)
    expect(assertions['categories:best-practices']?.[1].minScore).toBe(0.9)
  })

  it('collects at least five runs per URL', () => {
    expect(config.ci.collect.numberOfRuns).toBeGreaterThanOrEqual(5)
  })

  it('aggregates every category by median across the runs', () => {
    const { assertions } = config.ci.assert
    for (const key of ['categories:performance', 'categories:accessibility', 'categories:best-practices']) {
      expect(assertions[key]?.[1].aggregationMethod, key).toBe('median')
    }
  })

  it('recognises the coloured Vite ready line', () => {
    // Vite prints the colon after a colour reset: "<bold>Local<reset>:".
    const readyLine = '  \u001b[1mLocal\u001b[22m:   http://localhost:4173/'
    expect(readyLine).toMatch(new RegExp(config.ci.collect.startServerReadyPattern, 'i'))
  })

  it('does not upload reports to the public Lighthouse storage', () => {
    expect(config.ci.upload.target).toBe('filesystem')
  })
})
