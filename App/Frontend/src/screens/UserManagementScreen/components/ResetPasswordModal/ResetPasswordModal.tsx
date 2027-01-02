/* eslint-disable jsdoc/require-jsdoc */
import { useState, useEffect } from 'react'
import { Alert, Modal, Form, Input } from 'antd'
import type { TFunction } from 'i18next'
import type { User } from '@shared/types'
import { exceedsPasswordByteLimit, meetsPasswordPolicy, scrollToFirstFormError } from '@shared/utils'
import { CurrentPasswordField, useReauthField } from '@shared/components/CurrentPasswordField'
import { PasswordRequirements } from './components'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

export interface ResetPasswordModalProps {
  open: boolean
  user: User | null
  /** The signed-in admin; null only outside an org session. Own password: profile dialog (#954). */
  currentUser: User | null
  onCancel: () => void
  onReset: (values: { password: string; current_password: string }) => Promise<void>
  t: TFunction
}

export function ResetPasswordModal({ open, user, currentUser, onCancel, onReset, t }: ResetPasswordModalProps) {
  const [form] = Form.useForm()
  const { markDirty, requestClose } = useDiscardGuard({
    open,
    onDiscard: () => {
      form.resetFields()
      onCancel()
    },
  })
  const [passwordValue, setPasswordValue] = useState('')
  const { handleReauthError } = useReauthField(form, open)
  const isSelf = !!user && !!currentUser && currentUser.id === user.id

  useEffect(() => {
    if (!open) {
      setPasswordValue('')
    }
  }, [open])

  const handleOk = async () => {
    try {
      const values = await form.validateFields()
      await onReset(values)
      form.resetFields()
    } catch (err) {
      // API error toast in parent; validation errors just need a scroll
      handleReauthError(err)
      scrollToFirstFormError(form, err)
    }
  }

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
        return Promise.reject(new Error(exceedsPasswordByteLimit(value) ? t('errors.user.password_too_long') : ''))
      },
    },
  ]

  return (
    <Modal
      title={
        user
          ? `${t('users.reset_password_modal_title', 'Passwort zurücksetzen für')}: ${user.username}`
          : t('users.reset_password_modal_title', 'Passwort zurücksetzen')
      }
      open={open}
      onCancel={requestClose}
      onOk={handleOk}
      okButtonProps={{ disabled: isSelf }}
      destroyOnHidden
    >
      {isSelf && <Alert type="info" showIcon style={{ marginBottom: 16 }} message={t('users.self_credentials_hint')} />}
      <Form form={form} onValuesChange={markDirty} layout="vertical" disabled={isSelf}>
        <Form.Item
          name="password"
          label={t('users.new_password', 'Neues Passwort')}
          rules={passwordRules}
          style={{ marginBottom: '8px' }}
        >
          <Input.Password onChange={(e) => setPasswordValue(e.target.value)} />
        </Form.Item>
        <PasswordRequirements value={passwordValue} t={t} />
        {/* Every reset needs the signed-in admin's own current password. */}
        <CurrentPasswordField t={t} hint={t('users.reauth.reset_password_hint')} />
      </Form>
    </Modal>
  )
}
