/* eslint-disable jsdoc/require-jsdoc -- many small inline handlers below; see BlockAssignmentTable.tsx for the same pattern. */
/**
 * useBlockList Hook — BlockList's modal/expand state and lazy detail loading.
 *
 * AT-176: the paginated blocks list itself is now owned by `<EntityList />`
 * (via `listKey` forcing a reload after create/edit), not by this hook —
 * unlike the pre-AT-176 version, which fetched and held the full `blocks`
 * array here.
 */

import { useState } from 'react'
import { App } from 'antd'
import { useTranslation } from 'react-i18next'
import { blockService } from '@shared/services/block'
import { translateApiError } from '@shared/utils'
import type { Block } from '@shared/types/block'

/**
 * Encapsulates BlockList's modal state, lazy-loaded per-block item details,
 * and create/edit handlers.
 * @returns EntityList reload key, modal state, lazy-loaded details, and handlers for BlockList's JSX.
 */
export function useBlockList() {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()

  const [listKey, setListKey] = useState(0)
  const [modalOpen, setModalOpen] = useState(false)
  const [blockToEdit, setBlockToEdit] = useState<Block | null>(null)

  // Track detailed block assignments that are loaded (lazy-load)
  const [loadedDetails, setLoadedDetails] = useState<Record<number, Block>>({})
  const [loadingDetails, setLoadingDetails] = useState<Record<number, boolean>>({})

  const reload = () => setListKey((prev) => prev + 1)

  const fetchBlockDetails = async (id: number) => {
    setLoadingDetails((prev) => ({ ...prev, [id]: true }))
    try {
      const details = await blockService.getBlockById(id)
      setLoadedDetails((prev) => ({ ...prev, [id]: details }))
    } catch (error) {
      message.error(translateApiError(error, t('common.error_load')))
    } finally {
      setLoadingDetails((prev) => ({ ...prev, [id]: false }))
    }
  }

  const handleEdit = (block: Block) => {
    setBlockToEdit(block)
    setModalOpen(true)
  }

  const handleCreate = () => {
    setBlockToEdit(null)
    setModalOpen(true)
  }

  const handleModalSuccess = (updatedOrNewBlock: Block) => {
    if (blockToEdit) {
      fetchBlockDetails(updatedOrNewBlock.id)
    }
    reload()
  }

  const handleExpand = (expanded: boolean, record: Block) => {
    if (expanded && !loadedDetails[record.id]) {
      fetchBlockDetails(record.id)
    }
  }

  return {
    listKey,
    modalOpen,
    setModalOpen,
    blockToEdit,
    loadedDetails,
    loadingDetails,
    handleEdit,
    handleCreate,
    handleModalSuccess,
    handleExpand,
  }
}
