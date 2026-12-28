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
    collect: { numberOfRuns: number }
    assert: { assertions: Record<string, [string, { minScore: number; aggregationMethod?: string }]> }
  }
}

describe('lighthouse CI measurement', () => {
  it('keeps the category thresholds unchanged', () => {
    const { assertions } = config.ci.assert
    expect(assertions['categories:performance']?.[1].minScore).toBe(0.6)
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
})
