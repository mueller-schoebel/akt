import { describe, expect, it } from 'vitest'
import { axisLineStroke, axisTick, gridStroke, tooltipContentStyle } from './chartStyles'

describe('dashboard chart styles (AT-293)', () => {
  it('routes all chart chrome colours through theme variables, never raw colours', () => {
    const values = [
      axisTick.fill,
      axisLineStroke,
      gridStroke,
      tooltipContentStyle.background,
      tooltipContentStyle.color,
    ]
    for (const v of values) expect(String(v)).toMatch(/^var\(--color-/)
  })
})
