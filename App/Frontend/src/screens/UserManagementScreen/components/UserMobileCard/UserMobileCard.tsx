/**
 * UserMobileCard
 * Builds the compact card content for a single user, used by
 * UserManagementScreen's `renderMobileCard` prop on mobile viewports.
 */

import { Space, Tag, Typography } from 'antd'
import { UserOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import type { User } from '@shared/types'

const { Text } = Typography

/**
 * Builds the compact and expanded card content for a user record.
 * @param record - The user to render.
 * @param t - Translation function.
 * @returns Compact (username, email) and expanded (role, status) JSX.
 */
export function renderUserMobileCard(record: User, t: TFunction): EntityCardRenderResult {
  return {
    compact: (
      <Space>
        <UserOutlined />
        <div style={{ minWidth: 0 }}>
          <div>
            <Text strong>{record.username}</Text>
          </div>
          <Text type="secondary" style={{ fontSize: '0.85em' }}>
            {record.email}
          </Text>
        </div>
      </Space>
    ),
    expanded: (
      <Space size="small" wrap>
        <Tag color={record.role === 'admin' ? 'red' : 'green'}>
          {t(`users.roles.${record.role}`, record.role)}
        </Tag>
        <Tag color={record.is_active ? 'success' : 'default'}>
          {record.is_active
            ? t('users.status_active_val', 'Aktiv')
            : t('users.status_inactive_val', 'Inaktiv')}
        </Tag>
      </Space>
    ),
  }
}
