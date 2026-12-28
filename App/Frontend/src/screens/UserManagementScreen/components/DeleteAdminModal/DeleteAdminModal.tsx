import { useState } from 'react'
import { Form, Modal, Typography } from 'antd'
import type { TFunction } from 'i18next'
import type { User } from '@shared/types'
import { scrollToFirstFormError } from '@shared/utils'
import { CurrentPasswordField, useReauthField } from '@shared/components/CurrentPasswordField'

/** Props for {@link DeleteAdminModal}. */
export interface DeleteAdminModalProps {
  open: boolean
  /** The admin to delete. */
  user: User | null
  onCancel: () => void
  /** Deletes the admin; rejects on an API error so the field can react to re-auth errors. */
  onDelete: (currentPassword: string) => Promise<void>
  t: TFunction
}

/**
 * Delete confirmation for an admin account, which needs the caller's current password (#991).
 * Plain users keep the Popconfirm; a Popconfirm cannot collect a password.
 * @param props - Component props
 * @param props.open - Whether the modal is shown
 * @param props.user - The admin to delete
 * @param props.onCancel - Closes the modal
 * @param props.onDelete - Deletes the admin with the entered password
 * @param props.t - Translation function
 * @returns The confirmation modal
 */
export function DeleteAdminModal({ open, user, onCancel, onDelete, t }: DeleteAdminModalProps) {
  const [form] = Form.useForm()
  const { handleReauthError } = useReauthField(form, open)
  const [submitting, setSubmitting] = useState(false)

  /** Validates the password field, then deletes once; API errors reveal or clear the field. */
  const handleOk = async () => {
    if (submitting) return
    try {
      const values = await form.validateFields()
      setSubmitting(true)
      await onDelete(values.current_password)
    } catch (err) {
      // API error toast in parent; validation errors just need a scroll
      handleReauthError(err)
      scrollToFirstFormError(form, err)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      title={t('users.reauth.delete_admin_title')}
      open={open}
      onCancel={() => {
        form.resetFields()
        onCancel()
      }}
      onOk={handleOk}
      confirmLoading={submitting}
      okButtonProps={{ danger: true }}
      destroyOnHidden
    >
      <Typography.Paragraph>
        {t('users.reauth.delete_admin_confirm', { username: user?.username ?? '' })}
      </Typography.Paragraph>
      <Form form={form} layout="vertical">
        <CurrentPasswordField t={t} />
      </Form>
    </Modal>
  )
}
