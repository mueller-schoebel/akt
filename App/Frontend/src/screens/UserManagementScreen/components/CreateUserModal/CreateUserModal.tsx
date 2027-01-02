/* eslint-disable jsdoc/require-jsdoc */
import { useState, useEffect } from 'react'
import { Modal, Form, Input, Select } from 'antd'
import type { TFunction } from 'i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import type { UserFormData } from '@shared/types'
import {
  exceedsPasswordByteLimit,
  meetsPasswordPolicy,
  scrollToFirstFormError,
} from '@shared/utils'
import { CurrentPasswordField, useReauthField } from '@shared/components/CurrentPasswordField'
import { PasswordRequirements } from './components/PasswordRequirements'
import { HelpTooltip } from '@components/HelpTooltip'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

export interface CreateUserModalProps {
  open: boolean
  onCancel: () => void
  onCreate: (values: UserFormData) => Promise<void>
  t: TFunction
}

export function CreateUserModal({ open, onCancel, onCreate, t }: CreateUserModalProps) {
  const [form] = Form.useForm()
  const { markDirty, requestClose } = useDiscardGuard({
    open,
    onDiscard: () => {
      form.resetFields()
      onCancel()
    },
  })
  const [passwordValue, setPasswordValue] = useState('')
  // Creating an admin needs the caller's current password (#868).
  const role = Form.useWatch('role', form) as UserFormData['role']
  const { forced, handleReauthError } = useReauthField(form, open)

  useEffect(() => {
    if (!open) {
      setPasswordValue('')
    }
  }, [open])

  const handleOk = async () => {
    try {
      const values = await form.validateFields()
      await onCreate(values)
      form.resetFields()
    } catch (err) {
      // API error toast in parent; validation errors just need a scroll
      handleReauthError(err)
      scrollToFirstFormError(form, err)
    }
  }

  const [lockedOk, submitting] = useSubmitLock(handleOk)

  const passwordRules = [
    {
      required: true,
      message: t('users.validation.password_required', 'Bitte geben Sie ein Passwort ein.'),
    },
    {
      // Same rule as the backend (#954). The checklist names the missing parts; an over-long
      // password additionally gets the reason as field error.
      validator: (_: unknown, value: string) => {
        if (!value || meetsPasswordPolicy(value)) return Promise.resolve()
        return Promise.reject(
          new Error(exceedsPasswordByteLimit(value) ? t('errors.user.password_too_long') : '')
        )
      },
    },
  ]

  return (
    <Modal
      title={t('users.create_modal_title', 'Neuen Benutzer hinzufügen')}
      open={open}
      onCancel={requestClose}
      onOk={lockedOk}
      confirmLoading={submitting}
      destroyOnHidden
    >
      <Form form={form} onValuesChange={markDirty} layout="vertical" initialValues={{ role: 'user' }}>
        <Form.Item
          name="username"
          label={t('users.username', 'Benutzername')}
          rules={[
            {
              required: true,
              message: t(
                'users.validation.username_required',
                'Bitte geben Sie einen Benutzernamen ein.'
              ),
            },
          ]}
        >
          <Input />
        </Form.Item>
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
          <Input />
        </Form.Item>
        <Form.Item
          name="password"
          label={t('users.password', 'Passwort')}
          rules={passwordRules}
          style={{ marginBottom: '8px' }}
        >
          <Input.Password onChange={(e) => setPasswordValue(e.target.value)} />
        </Form.Item>
        <PasswordRequirements value={passwordValue} t={t} />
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
          <Select>
            <Select.Option value="user">{t('users.roles.user', 'User')}</Select.Option>
            <Select.Option value="admin">{t('users.roles.admin', 'Admin')}</Select.Option>
          </Select>
        </Form.Item>
        {(role === 'admin' || forced) && <CurrentPasswordField t={t} />}
      </Form>
    </Modal>
  )
}
