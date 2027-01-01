import { beforeAll, describe, expect, it } from 'vitest'
import i18n from '@shared/i18n/i18n'
import { formatSeriesTotal, formatWeek } from './formatMetrics'

describe('formatSeriesTotal', () => {
  const t = i18n.getFixedT('de', 'shared')

  beforeAll(async () => {
    await i18n.changeLanguage('de')
  })

  it('shows the exact total when no week is withheld', () => {
    expect(formatSeriesTotal({ total: 7, weeks: [0, 7] }, t)).toBe('7')
  })

  it('shows a lower bound that counts each withheld week as one', () => {
    expect(formatSeriesTotal({ total: null, weeks: [null, 9, null] }, t)).toBe('mind. 11')
  })

  it('shows 0 for a missing series', () => {
    expect(formatSeriesTotal(undefined, t)).toBe('0')
  })
})

describe('formatWeek', () => {
  it('formats the Monday in the given locale without a timezone shift', () => {
    expect(formatWeek('2026-12-28', 'de')).toBe('28.12.2026')
  })
})
