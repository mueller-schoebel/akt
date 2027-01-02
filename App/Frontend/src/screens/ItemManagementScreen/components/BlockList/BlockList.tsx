/* eslint-disable jsdoc/require-jsdoc -- terse inline table-column renderers
   below; see BlockAssignmentTable.tsx for the same established pattern. */
/**
 * BlockList Component
 * Displays all blocks with their periods and lazy-loaded items, via
 * `<EntityList />` (AT-176 — this used to build its own `<Table>`; see the
 * now-narrowed exception note in .agents/AGENTS.md §2).
 */

import { Space, Typography } from 'antd'
import { FolderOpenOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import EntityList from '@components/EntityList/EntityList'
import type { Block } from '@shared/types/block'
import { blockService } from '@shared/services/block'
import { BlockCreationModal } from '../ItemForm/BlockCreationModal/BlockCreationModal'
import { DrawLockedAlert } from '@shared/components/DrawLockedAlert'
import { useYear } from '@shared/context'
import { useBlockLock, usePermission } from '@shared/hooks'
import { useBlockList } from './hooks/useBlockList'
import { BlockItemsTable } from './BlockItemsTable'
import { renderBlockMobileCard } from './BlockMobileCard'
import * as styles from './BlockList.styles'

const { Text } = Typography

/**
 * BlockList Component - Displays all blocks with their periods and lazy-loaded items
 * Supports creation, editing, and deletion of blocks. Locks create/edit/delete once
 * the calendar year has a draw (AT-146), mirroring the backend. All three stay
 * hidden while the draw-status check is still loading, so the unlocked state never
 * flashes before flipping to locked once a draw is found.
 * @returns The block list.
 */
export function BlockList() {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()
  const { year: calendarYear, hasDraw, isLocked } = useBlockLock()
  const canWrite = usePermission('items', 'write') // AT-353: read-only users get no write actions
  const locksManagement = isLocked || !canWrite

  const {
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
  } = useBlockList()

  const columns = [
    {
      title: t('items.blocks_management.cols.name'),
      dataIndex: 'name',
      key: 'name',
      sorter: true,
      render: (name: string) => (
        <Space>
          <FolderOpenOutlined style={styles.folderIcon} />
          <Text strong>{name}</Text>
        </Space>
      ),
    },
    {
      title: t('items.blocks_management.cols.period'),
      dataIndex: 'start_day',
      key: 'start_day',
      sorter: true,
      render: (_: unknown, record: Block) => (
        <Text>
          {record.start_day.toString().padStart(2, '0')} -{' '}
          {record.end_day.toString().padStart(2, '0')}
        </Text>
      ),
    },
  ]

  return (
    <>
      {hasDraw && (
        <DrawLockedAlert
          message={t('items.blocks_management.locked_banner', { year: calendarYear })}
        />
      )}
      <EntityList<Block>
        key={listKey}
        title={t('items.blocks_management.tab_title')}
        entityNameSingular={t('items.blocks_management.entity_name_singular')}
        entityNamePlural={t('items.blocks_management.entity_name_plural')}
        service={{
          getAll: blockService.getAllBlocks,
          delete: blockService.deleteBlock,
        }}
        entitiesKey="blocks"
        describeDelete={(block) => ({ name: block.name, consequence: t('delete_consequences.block') })}
        columns={columns}
        searchPlaceholder={t('items.blocks_management.search_placeholder')}
        // Block names only, no personal data
        shareSearch
        hideCreateButton={locksManagement}
        hideEditAction={locksManagement}
        hideDeleteAction={locksManagement}
        onCreateClick={handleCreate}
        onEditClick={handleEdit}
        renderMobileCard={renderBlockMobileCard}
        expandable={{
          expandedRowRender: (record) => (
            <BlockItemsTable
              year={currentYear}
              details={loadedDetails[record.id]}
              isFetching={loadingDetails[record.id]}
            />
          ),
          onExpand: handleExpand,
        }}
      />

      <BlockCreationModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSuccess={handleModalSuccess}
        blockToEdit={blockToEdit}
      />
    </>
  )
}

export default BlockList
