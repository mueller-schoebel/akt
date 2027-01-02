/* eslint-disable jsdoc/require-jsdoc */
import { useEffect } from 'react'
import { Alert, Modal, Form, Input, Select, Switch } from 'antd'
import type { TFunction } from 'i18next'
import type { User } from '@shared/types'
import { scrollToFirstFormError } from '@shared/utils'
import { CurrentPasswordField, useReauthField } from '@shared/components/CurrentPasswordField'
import { needsAdminReauth } from './utils/needsAdminReauth'
import { HelpTooltip } from '@components/HelpTooltip'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

export interface EditUserModalProps {
  open: boolean
  user: User | null
  currentUser: User | null
  onCancel: () => void
  onEdit: (values: {
    email: string
    role: 'user' | 'admin'
    is_active: boolean
    current_password?: string
  }) => Promise<void>
  t: TFunction
}

export function EditUserModal({
  open,
  user,
  currentUser,
  onCancel,
  onEdit,
  t,
}: EditUserModalProps) {
  const [form] = Form.useForm()
  const { markDirty, requestClose } = useDiscardGuard({
    open,
    onDiscard: () => {
      form.resetFields()
      onCancel()
    },
  })
  const { forced, handleReauthError } = useReauthField(form, open)

  useEffect(() => {
    if (open && user) {
      form.setFieldsValue({
        email: user.email,
        role: user.role,
        is_active: user.is_active,
      })
    }
  }, [open, user, form])

  const handleOk = async () => {
    try {
      const values = await form.validateFields()
      await onEdit(values)
    } catch (err) {
      // API error toast in parent; validation errors just need a scroll
      handleReauthError(err)
      scrollToFirstFormError(form, err)
    }
  }

  const isSelf = !!user && !!currentUser && currentUser.id === user.id
  const role = Form.useWatch('role', form) as User['role'] | undefined
  const email = Form.useWatch('email', form) as string | undefined
  const isActive = Form.useWatch('is_active', form) as boolean | undefined
  const needsReauth = needsAdminReauth(user, { role, email, isActive })

  return (
    <Modal
      title={
        user
          ? `${t('users.edit_modal_title', 'Benutzer bearbeiten')}: ${user.username}`
          : t('users.edit_modal_title', 'Benutzer bearbeiten')
      }
      open={open}
      onCancel={requestClose}
      onOk={handleOk}
      destroyOnHidden
    >
      {/* Own credentials change in the profile dialog (re-auth there), not here (#954). */}
      {isSelf && (
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message={t('users.self_credentials_hint')}
        />
      )}
      <Form form={form} onValuesChange={markDirty} layout="vertical">
        <Form.Item
          name="email"
          label={t('users.email', 'E-Mail-Adresse')}
          rules={[
            {
              required: true,
              message: t(
                'users.validation.email_required',
                'Bitte geben Sie eine E-Mail-Adresse ein.'
              ),
            },
            {
              type: 'email',
              message: t(
                'users.validation.email_invalid',
                'Bitte geben Sie eine gültige E-Mail-Adresse ein.'
              ),
            },
          ]}
        >
          <Input disabled={isSelf} />
        </Form.Item>
        <Form.Item
          name="role"
          label={
            <>
              {t('users.role', 'Rolle')} <HelpTooltip helpKey="help.users.role" />
            </>
          }
          rules={[
            {
              required: true,
              message: t('users.validation.role_required', 'Bitte wählen Sie eine Rolle aus.'),
            },
          ]}
        >
          <Select disabled={isSelf}>
            <Select.Option value="user">{t('users.roles.user', 'User')}</Select.Option>
            <Select.Option value="admin">{t('users.roles.admin', 'Admin')}</Select.Option>
          </Select>
        </Form.Item>
        <Form.Item
          name="is_active"
          label={
            <>
              {t('users.status_active', 'Status aktiv')} <HelpTooltip helpKey="help.users.active" />
            </>
          }
          valuePropName="checked"
        >
          <Switch disabled={isSelf} />
        </Form.Item>
        {(needsReauth || forced) && <CurrentPasswordField t={t} />}
      </Form>
    </Modal>
  )
}
