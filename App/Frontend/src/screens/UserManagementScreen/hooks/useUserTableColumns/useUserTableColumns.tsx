/* eslint-disable jsdoc/require-jsdoc */
import { Space, Tag } from 'antd'
import { UserOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import type { TFunction } from 'i18next'
import type { User } from '@shared/types'

interface UseUserTableColumnsProps {
  t: TFunction
}

export function useUserTableColumns({ t }: UseUserTableColumnsProps): ColumnsType<User> {
  return [
    {
      title: t('users.username', 'Benutzername'),
      dataIndex: 'username',
      key: 'username',
      render: (text) => (
        <Space>
          <UserOutlined />
          <span style={{ fontWeight: 500 }}>{text}</span>
        </Space>
      ),
      sorter: true,
    },
    {
      title: t('users.email', 'E-Mail-Adresse'),
      dataIndex: 'email',
      key: 'email',
      sorter: true,
    },
    {
      title: t('users.role', 'Rolle'),
      dataIndex: 'role',
      key: 'role',
      render: (role: string) => {
        const color = role === 'admin' ? 'red' : 'green'
        return <Tag color={color}>{t(`users.roles.${role}`, role)}</Tag>
      },
      sorter: true,
    },
    {
      title: t('users.status_label', 'Status'),
      dataIndex: 'is_active',
      key: 'is_active',
      render: (isActive: boolean) => (
        <Tag color={isActive ? 'success' : 'default'}>
          {isActive
            ? t('users.status_active_val', 'Aktiv')
            : t('users.status_inactive_val', 'Inaktiv')}
        </Tag>
      ),
      // Sorted server-side (AT-148 follow-up) — matches
      // USER_SORTABLE_FIELDS['is_active'] on the backend (Task 2).
      sorter: true,
    },
  ]
}
