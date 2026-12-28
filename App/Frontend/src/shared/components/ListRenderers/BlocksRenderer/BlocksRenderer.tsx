/**
 * BlocksRenderer Component
 * Displays block assignment summary
 * Dumb component - renders only props
 */

import { Typography, Space } from 'antd'
import { useTranslation } from 'react-i18next'

const { Text } = Typography

/**
 * Block assignment information
 * id - Block assignment ID
 * block_name - Name of the block
 * quantity - Quantity assigned to this block
 */
export interface BlockAssignment {
  id: number
  block_name: string
  quantity: number
}

/**
 * Props for BlocksRenderer component
 * blocks - Array of block assignments to display
 * maxItemsDisplay - Maximum number of blocks to display before truncating
 */
export interface BlocksRendererProps {
  blocks?: BlockAssignment[] | null
  maxItemsDisplay?: number
}

/**
 * BlocksRenderer Component
 *
 * Displays block assignment summary with limited items display.
 * Shows first N blocks and indicates if there are more.
 * @param props - Component props
 * @param props.blocks - Array of block assignments to display
 * @param props.maxItemsDisplay - Maximum number of blocks to display (default: 3)
 * @returns Block assignment display with truncation indicator or placeholder
 */
export function BlocksRenderer({ blocks, maxItemsDisplay = 3 }: BlocksRendererProps) {
  const { t } = useTranslation('shared')

  if (!blocks || blocks.length === 0) {
    return <Text type="secondary">{t('renderers.blocks.empty')}</Text>
  }

  const displayBlocks = blocks.slice(0, maxItemsDisplay)
  const hasMore = blocks.length > maxItemsDisplay

  return (
    <Space orientation="vertical" size={0}>
      {displayBlocks.map((block) => (
        <div key={block.id}>
          <Text>{block.block_name}</Text>
          <Text type="secondary"> ({block.quantity})</Text>
        </div>
      ))}
      {hasMore && (
        <Text type="secondary">
          {t('renderers.blocks.more', { count: blocks.length - maxItemsDisplay })}
        </Text>
      )}
    </Space>
  )
}
