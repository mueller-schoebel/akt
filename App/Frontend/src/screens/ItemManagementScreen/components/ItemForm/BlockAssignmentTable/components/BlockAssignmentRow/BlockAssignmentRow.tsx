/**
 * BlockAssignmentRow Component - Renders a single block assignment row
 * Dumb component that receives all data and callbacks as props
 */

import { Select, InputNumber, Button, Popconfirm, Divider } from 'antd'
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import type { Block } from '@shared/types/block'
import { HelpTooltip } from '@components/HelpTooltip'
import { styles } from './BlockAssignmentRow.styles'

interface BlockAssignmentRowData {
  key: string
  block_id?: number
  quantity: number
}

interface BlockAssignmentRowProps {
  /**
   * Row data
   */
  record: BlockAssignmentRowData
  /**
   * Available blocks for selection
   */
  blocks: Block[]
  /**
   * Maximum quantity allowed (from parent item)
   */
  maxQuantity: number
  /**
   * Callback when block or quantity changes
   */
  onUpdate: (key: string, field: 'block_id' | 'quantity', value: number | undefined) => void
  /**
   * Callback when row is removed
   */
  onRemove: (key: string) => void
  /**
   * Callback to open block creation modal
   */
  onCreateBlockClick: () => void
}

/**
 * BlockAssignmentRow - Renders select for block and input for quantity
 * Used as table row renderer in BlockAssignmentTable
 * @param root0 - Component props
 * @param root0.record - The block assignment row data
 * @param root0.blocks - Available blocks for selection
 * @param root0.maxQuantity - Maximum quantity allowed from parent item
 * @param root0.onUpdate - Callback when block or quantity changes
 * @param root0.onRemove - Callback when row is removed
 * @param root0.onCreateBlockClick - Callback to open block creation modal
 * @returns React element rendering a table row with block selection and quantity
 */
export function BlockAssignmentRow({
  record,
  blocks,
  maxQuantity,
  onUpdate,
  onRemove,
  onCreateBlockClick,
}: BlockAssignmentRowProps) {
  const { t } = useTranslation('shared')

  return (
    <tr>
      <td>
        <Select
          placeholder={t('items.block_table.block_placeholder')}
          value={record.block_id}
          onChange={(value) => {
            onUpdate(record.key, 'block_id', value)
          }}
          style={styles.blockSelect}
          popupRender={(menu) => (
            <>
              {menu}
              <Divider style={styles.divider} />
              <Button
                type="text"
                icon={<PlusOutlined />}
                block
                onClick={onCreateBlockClick}
                style={styles.createBlockButton}
              >
                {t('items.block_table.new_block_option')}
              </Button>
            </>
          )}
        >
          {blocks.map((block) => (
            <Select.Option key={block.id} value={block.id}>
              {block.name}
            </Select.Option>
          ))}
        </Select>
      </td>
      <td>
        <InputNumber
          min={1}
          max={maxQuantity}
          value={record.quantity}
          onChange={(value) => onUpdate(record.key, 'quantity', value || 1)}
          style={styles.quantityInput}
        />
      </td>
      <td>
        <Popconfirm
          title={t('items.block_table.remove_confirm_title')}
          onConfirm={() => onRemove(record.key)}
          okText={t('items.block_table.remove_confirm_yes')}
          cancelText={t('items.block_table.remove_confirm_no')}
        >
          <HelpTooltip helpKey="help.items.removeBlockAssignment">
            <Button type="text" danger icon={<DeleteOutlined />} />
          </HelpTooltip>
        </Popconfirm>
      </td>
    </tr>
  )
}
