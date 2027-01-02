import { Select, Space } from 'antd'
import type { TFunction } from 'i18next'

/** Selected role filter value, or undefined for "all roles". */
export type RoleFilter = 'admin' | 'user' | undefined
/** Selected active-status filter value, or undefined for "all statuses". */
export type ActiveFilter = boolean | undefined

/** Props for UserFilters. */
export interface UserFiltersProps {
  roleFilter: RoleFilter
  activeFilter: ActiveFilter
  onRoleChange: (value: RoleFilter) => void
  onActiveChange: (value: ActiveFilter) => void
  t: TFunction
}

/**
 * UserFilters - Role and active-status filter dropdowns for UserManagementScreen (AT-148).
 *
 * Both filters are server-side (the user list is paginated), so the parent
 * screen is expected to trigger a refetch — and typically reset the page —
 * on every change here, rather than filtering client-side.
 * @param root0 - Component props.
 * @param root0.roleFilter - Currently selected role, or undefined for "all roles".
 * @param root0.activeFilter - Currently selected active state, or undefined for "all statuses".
 * @param root0.onRoleChange - Called with the new role filter value.
 * @param root0.onActiveChange - Called with the new active-state filter value.
 * @param root0.t - Translation function.
 * @returns The two filter dropdowns.
 */
export function UserFilters({
  roleFilter,
  activeFilter,
  onRoleChange,
  onActiveChange,
  t,
}: UserFiltersProps) {
  return (
    <Space>
      <Select<RoleFilter>
        allowClear
        aria-label={t('users.filters.role_label')}
        placeholder={t('users.filters.role_placeholder', 'Alle Rollen')}
        style={{ width: 160 }}
        value={roleFilter}
        onChange={onRoleChange}
        options={[
          { value: 'admin', label: t('users.roles.admin', 'Admin') },
          { value: 'user', label: t('users.roles.user', 'User') },
        ]}
      />
      <Select<'active' | 'inactive'>
        allowClear
        aria-label={t('users.filters.status_label')}
        placeholder={t('users.filters.status_placeholder', 'Alle Status')}
        style={{ width: 160 }}
        value={activeFilter === undefined ? undefined : activeFilter ? 'active' : 'inactive'}
        onChange={(value) =>
          onActiveChange(value === undefined ? undefined : value === 'active')
        }
        options={[
          { value: 'active', label: t('users.status_active_val', 'Aktiv') },
          { value: 'inactive', label: t('users.status_inactive_val', 'Inaktiv') },
        ]}
      />
    </Space>
  )
}
