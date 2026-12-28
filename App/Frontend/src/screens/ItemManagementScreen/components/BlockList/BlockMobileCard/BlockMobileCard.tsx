/**
 * BlockMobileCard
 * Builds the compact card content for a single block, used by BlockList's
 * `renderMobileCard` prop on mobile viewports. The lazy-loaded item list is
 * rendered by EntityList's `expandable` config inside the expanded card.
 */

import { Space, Typography } from 'antd'
import { FolderOpenOutlined } from '@ant-design/icons'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import type { Block } from '@shared/types/block'
import * as styles from '../BlockList.styles'

const { Text } = Typography

/**
 * Builds the compact card content for a block record.
 * @param record - The block to render.
 * @returns Compact (name, day period) JSX.
 */
export function renderBlockMobileCard(record: Block): EntityCardRenderResult {
  return {
    compact: (
      <Space align="start">
        <FolderOpenOutlined style={styles.folderIcon} />
        <div>
          <div>
            <Text strong>{record.name}</Text>
          </div>
          <Text type="secondary" style={{ fontSize: '0.85em' }}>
            {record.start_day.toString().padStart(2, '0')} -{' '}
            {record.end_day.toString().padStart(2, '0')}
          </Text>
        </div>
      </Space>
    ),
  }
}
