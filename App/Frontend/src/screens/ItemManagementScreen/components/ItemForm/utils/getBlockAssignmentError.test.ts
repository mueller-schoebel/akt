import { describe, it, expect } from 'vitest'
import i18n from '@shared/i18n/i18n'
import type { Block } from '@shared/types/block'
import { getBlockAssignmentError } from './getBlockAssignmentError'

const block = { id: 1, name: 'Woche 1', start_day: 3, end_day: 7 } as Block
const row = { key: 'a', block_id: 1, quantity: 2 }
const values = { quantity: 2, raffle_start_day: 3, raffle_end_day: 7 }
const check = (rows = [row], changed: Partial<typeof values> = {}) =>
  getBlockAssignmentError(i18n.t, rows, [block], { ...values, ...changed })

describe('getBlockAssignmentError', () => {
  it('accepts no rows and rows that fit quantity and period exactly', () => {
    expect(check([])).toBeNull()
    expect(check()).toBeNull()
  })

  it('reports a row without a block', () => {
    expect(check([{ ...row, block_id: undefined as unknown as number }])).toMatch(
      /einen Block auswählen/
    )
  })

  it('reports more assigned units than the prize has', () => {
    expect(check([row, { ...row, key: 'b' }])).toMatch(/\(4\).*\(2\)/)
  })

  it.each([{ raffle_start_day: 4 }, { raffle_end_day: 6 }])(
    'names the block that does not fit the raffle period (%o)',
    (changed) => {
      expect(check([row], changed)).toContain('Woche 1')
    }
  )
})
