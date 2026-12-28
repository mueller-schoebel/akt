/* eslint-disable jsdoc/require-jsdoc */
/**
 * User management modal state + mutation handlers.
 *
 * Extracted from UserManagementScreen to keep that file under this
 * project's 200-line-per-file convention — owns everything needed to
 * open/close the create/edit/reset-password/permissions/delete-admin modals and to
 * carry out their submit actions (service call, success toast + list
 * refresh, or translated error toast).
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { App } from 'antd'
import { userService } from '@shared/services/user/userService'
import type { User, UserFormData } from '@shared/types'
import { getErrorMessage } from '../../utils/handlers'

/**
 * @returns Modal visibility/selection state, the list's remount key, and
 * every submit handler UserManagementScreen wires to its modals.
 */
export function useUserManagementActions() {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()

  const [listKey, setListKey] = useState(0)
  const [selectedUser, setSelectedUser] = useState<User | null>(null)
  const [createModalVisible, setCreateModalVisible] = useState(false)
  const [editModalVisible, setEditModalVisible] = useState(false)
  const [resetModalVisible, setResetModalVisible] = useState(false)
  const [permissionsModalVisible, setPermissionsModalVisible] = useState(false)
  const [deleteAdminModalVisible, setDeleteAdminModalVisible] = useState(false)

  const refreshList = () => setListKey((prev) => prev + 1)

  const openEditModal = (user: User) => {
    setSelectedUser(user)
    setEditModalVisible(true)
  }

  const openResetModal = (user: User) => {
    setSelectedUser(user)
    setResetModalVisible(true)
  }

  const openPermissionsModal = (user: User) => {
    setSelectedUser(user)
    setPermissionsModalVisible(true)
  }

  const openDeleteAdminModal = (user: User) => {
    setSelectedUser(user)
    setDeleteAdminModalVisible(true)
  }

  const handleCreate = async (values: UserFormData) => {
    try {
      await userService.createUser(values)
      message.success(t('users.messages.create_success', 'Benutzer erfolgreich erstellt'))
      setCreateModalVisible(false)
      refreshList()
    } catch (err: unknown) {
      message.error(
        getErrorMessage(err, t, 'users.messages.create_error', 'Fehler beim Erstellen des Benutzers')
      )
      throw err
    }
  }

  const handleEdit = async (values: {
    email: string
    role: 'user' | 'admin'
    is_active: boolean
    current_password?: string
  }) => {
    if (!selectedUser) return
    try {
      await userService.updateUser(selectedUser.id, values)
      message.success(t('users.messages.update_success', 'Benutzer erfolgreich aktualisiert'))
      setEditModalVisible(false)
      refreshList()
    } catch (err: unknown) {
      message.error(
        getErrorMessage(err, t, 'users.messages.update_error', 'Fehler beim Aktualisieren des Benutzers')
      )
      throw err
    }
  }

  const handleResetPassword = async (values: { password?: string; current_password?: string }) => {
    if (!selectedUser || !values.password) return
    try {
      await userService.resetPassword(selectedUser.id, values.password, values.current_password)
      message.success(
        t('users.messages.reset_password_success', 'Passwort erfolgreich zurückgesetzt')
      )
      setResetModalVisible(false)
    } catch (err: unknown) {
      message.error(
        getErrorMessage(
          err,
          t,
          'users.messages.reset_password_error',
          'Fehler beim Zurücksetzen des Passworts'
        )
      )
      throw err
    }
  }

  const handleSetPermissions = async (features: string[], currentPassword?: string) => {
    if (!selectedUser) return
    try {
      await userService.setUserPermissions(selectedUser.id, features, currentPassword)
      message.success(
        t('users.messages.set_permissions_success', 'Berechtigungen erfolgreich aktualisiert')
      )
      setPermissionsModalVisible(false)
      refreshList()
    } catch (err: unknown) {
      message.error(
        getErrorMessage(
          err,
          t,
          'users.messages.set_permissions_error',
          'Fehler beim Aktualisieren der Berechtigungen'
        )
      )
      throw err
    }
  }

  // Rethrows only when asked to, so the delete-admin modal can react to re-auth errors (#991)
  // while the plain-user Popconfirm keeps its swallow-and-toast behaviour.
  const deleteUser = async (id: number, currentPassword?: string, rethrow = false) => {
    try {
      await userService.deleteUser(id, currentPassword)
      message.success(t('users.messages.delete_success', 'Benutzer erfolgreich gelöscht'))
      setDeleteAdminModalVisible(false)
      refreshList()
    } catch (err: unknown) {
      message.error(
        getErrorMessage(err, t, 'users.messages.delete_error', 'Fehler beim Löschen des Benutzers')
      )
      if (rethrow) throw err
    }
  }

  const handleDelete = (id: number) => deleteUser(id)

  const handleDeleteAdmin = async (currentPassword: string) => {
    if (!selectedUser) return
    await deleteUser(selectedUser.id, currentPassword, true)
  }

  return {
    listKey,
    refreshList,
    selectedUser,
    createModalVisible,
    editModalVisible,
    resetModalVisible,
    permissionsModalVisible,
    deleteAdminModalVisible,
    openCreateModal: () => setCreateModalVisible(true),
    closeCreateModal: () => setCreateModalVisible(false),
    openEditModal,
    closeEditModal: () => setEditModalVisible(false),
    openResetModal,
    closeResetModal: () => setResetModalVisible(false),
    openPermissionsModal,
    closePermissionsModal: () => setPermissionsModalVisible(false),
    openDeleteAdminModal,
    closeDeleteAdminModal: () => setDeleteAdminModalVisible(false),
    handleCreate,
    handleEdit,
    handleResetPassword,
    handleSetPermissions,
    handleDelete,
    handleDeleteAdmin,
  }
}
