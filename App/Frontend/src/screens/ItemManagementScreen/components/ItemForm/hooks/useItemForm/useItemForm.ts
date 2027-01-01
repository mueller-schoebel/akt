/* eslint-disable jsdoc/require-jsdoc -- many small inline handlers below; see BlockAssignmentTable.tsx for the same pattern. */
/**
 * useItemForm Hook — ItemForm's state/data-loading/submit logic, extracted
 * so ItemForm.tsx stays a thin view (AT-181: was past the 200-line limit).
 */

import { useEffect, useState } from 'react'
import { Form, App } from 'antd'
import { useTranslation } from 'react-i18next'
import { LONG_ERROR_SECONDS } from '@shared/constants/app'
import { itemService } from '@shared/services/item'
import { donatorService } from '@shared/services/donator'
import { blockService } from '@shared/services/block'
import { translateApiError } from '@shared/utils'
import type { Item, ItemFormData } from '@shared/types/item'
import type { Donator } from '@shared/types/donator'
import type { Block } from '@shared/types/block'
import { useBlockAssignmentRows } from '../useBlockAssignmentRows'
import { useDonatorSingleDay } from '../useDonatorSingleDay'

/**
 * Encapsulates ItemForm's state, data loading, and submit handling.
 * @param item - The item being edited, or undefined when creating.
 * @param currentYear - The tombola year new items should be created under.
 * @param onSuccess - Called after a successful create/update.
 * @returns Form instance, reference data, and handlers for ItemForm's JSX.
 */
export function useItemForm(item: Item | undefined, currentYear: number, onSuccess: () => void) {
  const { t } = useTranslation('shared')
  const [form] = Form.useForm()
  const raffleStartDay = Form.useWatch('raffle_start_day', form)
  const raffleEndDay = Form.useWatch('raffle_end_day', form)
  const singleBlock: boolean = Form.useWatch('raffle_as_single_block', form) ?? false
  const { message } = App.useApp()
  const [loading, setLoading] = useState(false)
  const [donators, setDonators] = useState<Donator[]>([])
  const donatorSingleDay = useDonatorSingleDay(form, donators, item)
  const [blocks, setBlocks] = useState<Block[]>([])
  const {
    blockAssignments,
    setBlockAssignments,
    getTotalAssignedQuantity,
    handleAddBlockAssignment,
    handleRemoveBlockAssignment,
    handleBlockAssignmentChange,
  } = useBlockAssignmentRows()
  const [maxQuantity, setMaxQuantity] = useState<number>(item?.quantity || 1)
  const [isBlockModalOpen, setIsBlockModalOpen] = useState(false)
  const [isDonatorModalOpen, setIsDonatorModalOpen] = useState(false)

  useEffect(() => {
    const loadData = async () => {
      try {
        const [allDonators, blocksResponse] = await Promise.all([
          donatorService.getAllDonatorsUnpaged(),
          blockService.getAllBlocks(1, 100),
        ])
        setDonators(allDonators)
        setBlocks(blocksResponse.blocks || [])
      } catch {
        message.error(t('items.form.load_error'))
      }
    }
    loadData()
    // Mount-only: message/t excluded deliberately (AT-199 review) — including
    // them re-runs this on every render where either changes identity.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (item) {
      const { quantity, block_assignments } = item
      // Only the fields that have a Form.Item are read back on submit.
      form.setFieldsValue(item)
      setMaxQuantity(quantity)
      if (block_assignments && block_assignments.length > 0) {
        setBlockAssignments(
          block_assignments.map((a, i) => ({
            key: `${a.id || i}`,
            block_id: a.block_id,
            quantity: a.quantity,
          }))
        )
      }
    } else {
      form.setFieldsValue({
        raffle_start_day: 1,
        raffle_end_day: 24,
        quantity: 1,
        raffle_as_single_block: false,
      })
      setMaxQuantity(1)
    }
  }, [item, form, setBlockAssignments])

  const handleQuantityChange = (val: number | null) => {
    if (val && val > 0) setMaxQuantity(val)
  }

  const handleSubmit = async (values: ItemFormData) => {
    setLoading(true)
    try {
      const useSingleBlock = !!values.raffle_as_single_block
      const assignmentsLocked = useSingleBlock || donatorSingleDay
      const totalAssigned = assignmentsLocked ? 0 : getTotalAssignedQuantity()
      if (totalAssigned > values.quantity) {
        message.error(t('items.form.overlimit_error', { totalAssigned, quantity: values.quantity }))
        setLoading(false)
        return
      }

      // Validate compatibility of block assignments with the item's raffle range
      const invalidAssignment = blockAssignments.find((a) => {
        if (assignmentsLocked || !a.block_id) return false
        const block = blocks.find((b) => b.id === a.block_id)
        if (!block) return false
        return values.raffle_start_day > block.start_day || values.raffle_end_day < block.end_day
      })

      if (invalidAssignment) {
        const block = blocks.find((b) => b.id === invalidAssignment.block_id)
        message.error(t('items.form.incompatible_block_error', { blockName: block?.name }))
        setLoading(false)
        return
      }

      // Manual assignments are overwritten (removed) by the implicit block.
      const removedAssignments =
        item && assignmentsLocked && !item.raffle_as_single_block
          ? item.block_assignments.length
          : 0
      const validBlockAssignments = (assignmentsLocked ? [] : blockAssignments)
        .filter((a) => a.block_id && a.quantity > 0)
        .map((a) => ({ block_id: a.block_id!, quantity: a.quantity }))

      if (item) {
        const updateData: Partial<ItemFormData> = {
          name: values.name,
          quantity: values.quantity,
          donator_id: values.donator_id,
          raffle_start_day: values.raffle_start_day,
          raffle_end_day: values.raffle_end_day,
          raffle_as_single_block: useSingleBlock,
          unit_price: values.unit_price,
          notes: values.notes,
          block_assignments: validBlockAssignments, // [] removes the last assignment
        }
        await itemService.updateItem(item.id, updateData)
        message.success(t('items.form.success_update'))
        if (removedAssignments > 0) {
          message.info(t('items.form.single_block_removed', { count: removedAssignments }))
        }
      } else {
        const formData: ItemFormData = {
          ...values,
          raffle_as_single_block: useSingleBlock,
          year: currentYear,
          block_assignments: validBlockAssignments.length > 0 ? validBlockAssignments : undefined,
        }
        await itemService.createItem(formData)
        message.success(t('items.form.success_create'))
      }
      onSuccess()
    } catch (error: unknown) {
      const errorMessage = translateApiError(error, t('items.form.save_error'))
      message.error(errorMessage, LONG_ERROR_SECONDS)
    } finally {
      setLoading(false)
    }
  }

  return {
    form,
    raffleStartDay,
    raffleEndDay,
    singleBlock,
    donatorSingleDay,
    existingAssignmentCount: item?.raffle_as_single_block
      ? 0
      : (item?.block_assignments.length ?? 0),
    loading,
    donators,
    setDonators,
    blocks,
    setBlocks,
    blockAssignments,
    maxQuantity,
    isBlockModalOpen,
    setIsBlockModalOpen,
    isDonatorModalOpen,
    setIsDonatorModalOpen,
    handleQuantityChange,
    handleAddBlockAssignment,
    handleRemoveBlockAssignment,
    handleBlockAssignmentChange,
    handleSubmit,
  }
}
