import { describe, it, expect } from 'vitest'
import { hasUnits, sumByStatus } from './sumByStatus'

describe('sumByStatus', () => {
  it('sums each status over all days', () => {
    const totals = sumByStatus([
      { day: 1, offen: 2, verteilt: 1, problem: 0 },
      { day: 2, offen: 3, verteilt: 0, problem: 4 },
    ])

    expect(totals).toEqual({ offen: 5, verteilt: 1, problem: 4 })
  })

  it('returns zeros for no days', () => {
    expect(sumByStatus([])).toEqual({ offen: 0, verteilt: 0, problem: 0 })
  })
})

describe('hasUnits', () => {
  it('is false for a day without units and true otherwise', () => {
    expect(hasUnits({ day: 1, offen: 0, verteilt: 0, problem: 0 })).toBe(false)
    expect(hasUnits({ day: 1, offen: 0, verteilt: 0, problem: 1 })).toBe(true)
  })
})
