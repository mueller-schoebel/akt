import { useEffect, useState } from 'react'
import { App, Form, Input, Modal, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { CurrentPasswordField } from '@shared/components/CurrentPasswordField'
import { useAuth } from '@shared/hooks'
import { isSuperAdmin } from '@shared/types/auth'
import { isApiError, scrollToFirstFormError, translateApiError } from '@shared/utils'
import { buildProfilePayload } from './utils/profilePayload'
import { getProfileFormRules } from './utils/profileRules'
import type { ProfileFormValues } from './utils/profilePayload'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

/** Props for {@link ProfileModal}. */
export interface ProfileModalProps {
  /** Whether the dialog is open. */
  open: boolean
  /** Called when the dialog closes (cancel or successful save). */
  onClose: () => void
}

/**
 * Self-service dialog for the signed-in org user: change the own email and/or password via
 * `PUT /api/auth/profile` (#954). Every change needs the current password. A password change
 * revokes all earlier tokens server-side; `updateProfile` swaps in the re-issued access token,
 * so the session continues instead of logging out.
 * @param props - Component props.
 * @param props.open - Whether the dialog is open.
 * @param props.onClose - Called when the dialog closes.
 * @returns The profile dialog, or null for a super admin (the endpoint does not serve them).
 */
export function ProfileModal({ open, onClose }: ProfileModalProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const { user, updateProfile } = useAuth()
  const [form] = Form.useForm<ProfileFormValues>()
  const [submitting, setSubmitting] = useState(false)
  const currentEmail = user && !isSuperAdmin(user) ? user.email : ''

  const { markDirty, requestClose } = useDiscardGuard({
    open,
    /** Drops the input and closes. */
    onDiscard: () => {
      form.resetFields()
      onClose()
    },
  })

  useEffect(() => {
    if (open) {
      form.setFieldsValue({ email: currentEmail })
    }
  }, [open, currentEmail, form])

  if (!user || isSuperAdmin(user)) return null
  const rules = getProfileFormRules(t)

  /** Resets the form and closes the dialog. */
  const close = () => {
    form.resetFields()
    onClose()
  }

  /**
   * Maps a failed save to a field error (by `error_code`) or a translated toast; never shows
   * the raw backend message.
   * @param error - The error the save failed with.
   */
  const handleSaveError = (error: unknown) => {
    const code = isApiError(error) ? error.errorCode : undefined
    if (code === 'auth.reauth_invalid' || code === 'auth.reauth_required') {
      const refused = translateApiError(error, t('profile.errors.save_failed'))
      form.setFields([{ name: 'current_password', value: undefined, errors: [refused] }])
    } else if (code === 'user.password_too_weak') {
      form.setFields([{ name: 'password', errors: [translateApiError(error, t('profile.validation.password_too_weak'))] }])
    } else if (code === 'user.password_too_long') {
      form.setFields([{ name: 'password', errors: [translateApiError(error, t('errors.user.password_too_long'))] }])
    } else if (code === 'user.email_invalid' || code === 'user.email_exists') {
      form.setFields([{ name: 'email', errors: [translateApiError(error, t('profile.validation.email_invalid'))] }])
    } else {
      message.error(translateApiError(error, t('profile.errors.save_failed')))
    }
  }

  /** Validates, sends only the changed fields and maps the outcome to a toast or field error. */
  const handleOk = async () => {
    let values: ProfileFormValues
    try {
      values = await form.validateFields()
    } catch (err) {
      scrollToFirstFormError(form, err)
      return
    }

    const payload = buildProfilePayload(values, currentEmail)
    if (!payload) {
      message.info(t('profile.validation.no_changes'))
      return
    }

    setSubmitting(true)
    try {
      await updateProfile(payload)
      message.success(payload.password ? t('profile.success_password') : t('profile.success_email'))
      close()
    } catch (error) {
      handleSaveError(error)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      title={t('profile.title')}
      open={open}
      onCancel={requestClose}
      onOk={handleOk}
      okText={t('profile.save')}
      cancelText={t('profile.cancel')}
      confirmLoading={submitting}
      destroyOnHidden
    >
      <Typography.Paragraph type="secondary">{t('profile.intro')}</Typography.Paragraph>
      <Form form={form} onValuesChange={markDirty} layout="vertical" initialValues={{ email: currentEmail }}>
        <Form.Item
          name="email"
          label={t('profile.email')}
          rules={rules.email}
        >
          <Input autoComplete="email" />
        </Form.Item>
        <Form.Item
          name="password"
          label={t('profile.new_password')}
          extra={t('profile.new_password_hint')}
          rules={rules.password}
        >
          <Input.Password autoComplete="new-password" />
        </Form.Item>
        <Form.Item
          name="confirm_password"
          label={t('profile.confirm_password')}
          dependencies={['password']}
          rules={rules.confirmPassword}
        >
          <Input.Password autoComplete="new-password" />
        </Form.Item>
        <CurrentPasswordField t={t} hint={t('profile.current_password_hint')} />
      </Form>
    </Modal>
  )
}
