/* eslint-disable jsdoc/require-jsdoc */
import { useTranslation } from 'react-i18next'
import { Button, Popconfirm, Space } from 'antd'
import {
  EditOutlined,
  KeyOutlined,
  DeleteOutlined,
  UserOutlined,
  SafetyOutlined,
} from '@ant-design/icons'
import { useAuth, useUrlState } from '@shared/hooks'
import { oneOf, writeUrlParam } from '@shared/utils/urlState'
import type { User } from '@shared/types'
import { isSuperAdmin } from '@shared/types'
import EntityList from '@components/EntityList/EntityList'
import {
  CreateUserModal,
  DeleteAdminModal,
  EditUserModal,
  PermissionsModal,
  renderUserMobileCard,
  ResetPasswordModal,
  UserFilters,
  type RoleFilter,
  type ActiveFilter,
} from './components'
import { useUserTableColumns, useUserEntityService, useUserManagementActions } from './hooks'

export function UserManagementScreen() {
  const { t } = useTranslation('shared')
  const { user: authPrincipal } = useAuth()
  // This screen only renders inside the org-scoped tab layout (MainContent
  // routes SuperAdmin principals to SuperAdminScreen instead), so the
  // principal here is always a User in practice — narrow explicitly rather
  // than trusting that at the type level.
  const currentUser = authPrincipal && !isSuperAdmin(authPrincipal) ? authPrincipal : null

  const actions = useUserManagementActions()

  // Role/status filters (AT-148) — server-side, since the list is paginated;
  // bumping listKey on change remounts EntityList so page/sort reset too.
  const [role, setRole] = useUrlState<string>('users.role', '', oneOf('admin', 'user'))
  const [status, setStatus] = useUrlState<string>('users.active', '', oneOf('true', 'false'))
  const roleFilter = (role || undefined) as RoleFilter
  const activeFilter: ActiveFilter = status ? status === 'true' : undefined

  // Adapter service for EntityList
  const entityService = useUserEntityService(roleFilter, activeFilter)
  const handleRoleFilterChange = (value: RoleFilter) => {
    setRole(value ?? '')
    writeUrlParam('users.page', null)
    actions.refreshList()
  }

  const handleActiveFilterChange = (value: ActiveFilter) => {
    setStatus(value === undefined ? '' : String(value))
    writeUrlParam('users.page', null)
    actions.refreshList()
  }

  const columns = useUserTableColumns({ t })
  const isSelf = (id: number) => currentUser?.id === id

  return (
    <>
      <EntityList<User>
        key={actions.listKey}
        title={t('users.title', 'Benutzerverwaltung')}
        entityNameSingular={t('users.singular', 'Benutzer')}
        entityNamePlural={t('users.plural', 'Benutzer')}
        icon={<UserOutlined />}
        service={entityService}
        entitiesKey="users"
        columns={columns}
        searchPlaceholder={t('users.search_placeholder', 'Benutzername oder E-Mail suchen...')}
        customFilters={
          <UserFilters
            roleFilter={roleFilter}
            activeFilter={activeFilter}
            onRoleChange={handleRoleFilterChange}
            onActiveChange={handleActiveFilterChange}
            t={t}
          />
        }
        onCreateClick={actions.openCreateModal}
        renderMobileCard={(record: User) => renderUserMobileCard(record, t)}
        hideEditAction={true}
        hideDeleteAction={true}
        additionalActions={(record: User) => (
          <Space size="small">
            <Button
              type="text"
              icon={<EditOutlined />}
              aria-label={t('help.users.edit')}
              onClick={() => actions.openEditModal(record)}
            />
            <Button
              type="text"
              icon={<KeyOutlined />}
              aria-label={t('help.users.resetPassword')}
              onClick={() => actions.openResetModal(record)}
              disabled={isSelf(record.id)}
            />
            {record.role !== 'admin' && (
              <Button
                type="text"
                icon={<SafetyOutlined />}
                aria-label={t('help.users.permissions')}
                onClick={() => actions.openPermissionsModal(record)}
              />
            )}
            {record.role === 'admin' ? (
              // Deleting an admin needs the caller's password (#991): a modal, not a Popconfirm.
              <Button
                type="text"
                danger
                icon={<DeleteOutlined />}
                aria-label={t('help.users.delete')}
                disabled={isSelf(record.id)}
                onClick={() => actions.openDeleteAdminModal(record)}
              />
            ) : (
              <Popconfirm
                title={t('entity_list.delete_confirm_title', {
                  entity: t('users.singular', 'Benutzer'),
                })}
                description={t('entity_list.delete_confirm_desc', {
                  entity: t('users.singular', 'Benutzer'),
                })}
                onConfirm={() => actions.handleDelete(record.id)}
                okText={t('entity_list.yes')}
                cancelText={t('entity_list.no')}
              >
                <Button type="text" danger icon={<DeleteOutlined />} aria-label={t('help.users.delete')} />
              </Popconfirm>
            )}
          </Space>
        )}
      />

      <CreateUserModal
        open={actions.createModalVisible}
        onCancel={actions.closeCreateModal}
        onCreate={actions.handleCreate}
        t={t}
      />

      <EditUserModal
        open={actions.editModalVisible}
        user={actions.selectedUser}
        currentUser={currentUser}
        onCancel={actions.closeEditModal}
        onEdit={actions.handleEdit}
        t={t}
      />

      <ResetPasswordModal
        open={actions.resetModalVisible}
        user={actions.selectedUser}
        currentUser={currentUser}
        onCancel={actions.closeResetModal}
        onReset={actions.handleResetPassword}
        t={t}
      />

      <PermissionsModal
        open={actions.permissionsModalVisible}
        user={actions.selectedUser}
        onCancel={actions.closePermissionsModal}
        onSubmit={actions.handleSetPermissions}
        t={t}
      />

      <DeleteAdminModal
        open={actions.deleteAdminModalVisible}
        user={actions.selectedUser}
        onCancel={actions.closeDeleteAdminModal}
        onDelete={actions.handleDeleteAdmin}
        t={t}
      />
    </>
  )
}
