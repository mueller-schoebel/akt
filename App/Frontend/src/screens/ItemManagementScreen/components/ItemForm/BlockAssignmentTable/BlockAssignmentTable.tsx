/* eslint-disable jsdoc/require-jsdoc */
/**
 * BlockAssignmentTable Component - Manages block assignments table
 * Smart component with add/remove/update logic and quantity calculations
 */

import {
  Button,
  Table,
  Space,
  Typography,
  Card,
  Select,
  InputNumber,
  Popconfirm,
  Divider,
} from 'antd'
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import type { Block } from '@shared/types/block'
import { HelpTooltip } from '@components/HelpTooltip'
import { styles } from './BlockAssignmentTable.styles'
import { BlockQuantitySummary } from './components/BlockQuantitySummary'

interface BlockAssignmentRowData {
  key: string
  block_id?: number
  quantity: number
}

interface BlockAssignmentTableProps {
  assignments: BlockAssignmentRowData[]
  blocks: Block[]
  maxQuantity: number
  onAdd: () => void
  onUpdate: (key: string, field: 'block_id' | 'quantity', value: number | undefined) => void
  onRemove: (key: string) => void
  /** Opens the block creation for the row with this key. */
  onCreateBlockClick: (key: string) => void
  raffleStartDay?: number
  raffleEndDay?: number
  disabled?: boolean
}

/**
 * BlockAssignmentTable - Renders table with block assignments and quantity management.
 * @param props - Component props.
 * @returns React element.
 */
export function BlockAssignmentTable(props: BlockAssignmentTableProps) {
  const {
    assignments,
    blocks,
    maxQuantity,
    onAdd,
    onUpdate,
    onRemove,
    onCreateBlockClick,
    raffleStartDay,
    raffleEndDay,
    disabled = false,
  } = props

  const { t } = useTranslation('shared')
  const { Text } = Typography

  const totalAssigned = assignments.reduce(function (sum, item) {
    return sum + (item.quantity || 0)
  }, 0)

  const isBlockCompatible = (block: Block) => {
    if (raffleStartDay === undefined || raffleEndDay === undefined) return true
    return raffleStartDay <= block.start_day && raffleEndDay >= block.end_day
  }

  const columns = [
    {
      title: t('items.block_table.block_header'),
      key: 'block',
      render: function (_: unknown, record: BlockAssignmentRowData, index: number) {
        return (
          <Select
            aria-label={t('items.block_table.block_field_label', { row: index + 1 })}
            placeholder={t('items.block_table.block_placeholder')}
            value={record.block_id}
            disabled={disabled}
            onChange={function (value) {
              onUpdate(record.key, 'block_id', value)
            }}
            style={styles.blockSelect}
            popupRender={function (menu) {
              return (
                <>
                  {menu}
                  <Divider style={styles.divider} />
                  <Button
                    type="text"
                    icon={<PlusOutlined />}
                    block
                    onClick={() => onCreateBlockClick(record.key)}
                    style={styles.createBlockButton}
                  >
                    {t('items.block_table.new_block_option')}
                  </Button>
                </>
              )
            }}
          >
            {blocks.map(function (block) {
              const isCompatible = isBlockCompatible(block)
              return (
                <Select.Option key={block.id} value={block.id} disabled={!isCompatible}>
                  {block.name} {!isCompatible && `(${t('items.block_table.incompatible_period')})`}
                </Select.Option>
              )
            })}
          </Select>
        )
      },
    },
    {
      title: t('items.block_table.quantity_header'),
      key: 'quantity',
      width: 120,
      render: function (_: unknown, record: BlockAssignmentRowData, index: number) {
        return (
          <InputNumber
            aria-label={t('items.block_table.quantity_field_label', { row: index + 1 })}
            min={1}
            max={maxQuantity}
            value={record.quantity}
            disabled={disabled}
            onChange={function (value) {
              onUpdate(record.key, 'quantity', value || 1)
            }}
            style={styles.quantityInput}
          />
        )
      },
    },
    {
      title: t('items.block_table.actions_header'),
      key: 'actions',
      width: 80,
      render: function (_: unknown, record: BlockAssignmentRowData) {
        return (
          // HelpTooltip outside: it does not pass the click handler of Popconfirm to its child.
          <HelpTooltip helpKey="help.items.removeBlockAssignment">
            <Popconfirm
              title={t('items.block_table.remove_confirm_title')}
              disabled={disabled}
              onConfirm={function () {
                onRemove(record.key)
              }}
              okText={t('items.block_table.remove_confirm_yes')}
              cancelText={t('items.block_table.remove_confirm_no')}
            >
              <Button
                type="text"
                danger
                icon={<DeleteOutlined />}
                disabled={disabled}
                aria-label={t('help.items.removeBlockAssignment')}
              />
            </Popconfirm>
          </HelpTooltip>
        )
      },
    },
  ]

  return (
    <Card size="small" style={styles.card}>
      <Space orientation="vertical" style={styles.containerSpace} size="small">
        <Space size="small" align="start">
          <BlockQuantitySummary total={maxQuantity} assigned={totalAssigned} />
          <HelpTooltip helpKey="help.items.blockAssignments" />
        </Space>

        <Table
          columns={columns}
          dataSource={assignments}
          pagination={false}
          size="small"
          scroll={{ x: 'max-content' }}
          locale={{ emptyText: t('items.block_table.empty_text') }}
        />

        <Button type="dashed" icon={<PlusOutlined />} onClick={onAdd} block disabled={disabled}>
          {t('items.block_table.add_btn')}
        </Button>

        {blocks.length === 0 && (
          <Text type="secondary">{t('items.block_table.no_blocks_tip')}</Text>
        )}
      </Space>
    </Card>
  )
}
