import type { TFunction } from 'i18next'
import type { Block } from '@shared/types/block'
import type { ItemFormData } from '@shared/types/item'
import type { BlockAssignmentRow } from '../hooks/useBlockAssignmentRows'

/**
 * Checks the block-assignment rows of the prize form before saving.
 * @param t - Translation function.
 * @param rows - The rows as entered.
 * @param blocks - All blocks.
 * @param values - The form values holding the prize's quantity and raffle period.
 * @returns The translated message of the first problem, or null if the rows can be saved.
 */
export function getBlockAssignmentError(
  t: TFunction,
  rows: BlockAssignmentRow[],
  blocks: Block[],
  values: Pick<ItemFormData, 'quantity' | 'raffle_start_day' | 'raffle_end_day'>
): string | null {
  if (rows.some((row) => !row.block_id)) return t('items.form.missing_block_error')

  const totalAssigned = rows.reduce((sum, row) => sum + row.quantity, 0)
  if (totalAssigned > values.quantity) {
    return t('items.form.overlimit_error', { totalAssigned, quantity: values.quantity })
  }

  const incompatible = blocks.find(
    (block) =>
      rows.some((row) => row.block_id === block.id) &&
      (values.raffle_start_day > block.start_day || values.raffle_end_day < block.end_day)
  )
  return incompatible
    ? t('items.form.incompatible_block_error', { blockName: incompatible.name })
    : null
}
