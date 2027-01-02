/* eslint-disable jsdoc/require-jsdoc */
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { Modal, Form, Input, Alert, Typography, Button, App } from 'antd'
import { organizationService } from '@shared/services/organization/organizationService'
import type { OrganizationCreateResponse, OrganizationFormData } from '@shared/types'
import { isFormValidationError, scrollToFirstFormError, translateApiError } from '@shared/utils'
import { HelpTooltip } from '@components/HelpTooltip'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

const slugHelp = <HelpTooltip helpKey="help.superadmin.orgSlug" />

const { Text, Paragraph } = Typography

export interface CreateOrganizationModalProps {
  open: boolean
  onCancel: () => void
  onSuccess: () => void
}

/**
 * Modal for creating a new organization (Super Admin only).
 *
 * Collects `name`, `slug`, `admin_username`, `admin_email` — deliberately no
 * password field, since the backend generates the initial admin's temporary
 * password itself. On success, the temp password is shown exactly once in a
 * dismissible result dialog; it is never persisted client-side (no
 * localStorage, no re-fetch capability, discarded from state on dismiss).
 * @param props - Component props.
 * @param props.open - Whether the create form is open.
 * @param props.onCancel - Called when the create form is cancelled.
 * @param props.onSuccess - Called after a successful creation (parent should close the form and reload the list).
 * @returns The create-organization modal (form + one-time temp-password reveal).
 */
export function CreateOrganizationModal({ open, onCancel, onSuccess }: CreateOrganizationModalProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [form] = Form.useForm<OrganizationFormData>()
  const [result, setResult] = useState<OrganizationCreateResponse | null>(null)
  const slugCheckTimeout = useRef<ReturnType<typeof setTimeout>>(undefined)
  const dropSlugCheck = useRef<() => void>(undefined)

  /**
   * Debounced async validator checking slug availability against the backend.
   *
   * Waits 400ms after the last keystroke before calling the API, so typing
   * doesn't fire a request per character. A network failure here resolves
   * (rather than blocking the form) since `create()` still enforces
   * uniqueness server-side regardless — this is best-effort live feedback,
   * not the actual enforcement.
   * @param _ - Unused rule object (antd validator signature).
   * @param value - Current slug field value.
   * @returns A promise resolving if the slug looks available, rejecting otherwise.
   */
  const validateSlugAvailable = (_: unknown, value: string) => {
    if (!value || !/^[a-z0-9-]+$/.test(value)) return Promise.resolve()
    if (slugCheckTimeout.current) clearTimeout(slugCheckTimeout.current)
    // A replaced check must still end, or a validation waiting on it hangs and keeps the
    // dialog locked. It fails, so that it can never let a slug through unchecked.
    dropSlugCheck.current?.()
    return new Promise<void>((resolve, reject) => {
      dropSlugCheck.current = () => reject(new Error(t('errors.organization.slug_exists')))
      slugCheckTimeout.current = setTimeout(() => {
        organizationService
          .checkSlugAvailable(value)
          .then((available) => {
            if (available) resolve()
            else reject(new Error(t('errors.organization.slug_exists')))
          })
          .catch(() => resolve())
      }, 400)
    })
  }

  const handleOk = async () => {
    let values: OrganizationFormData
    try {
      values = await form.validateFields()
    } catch (err: unknown) {
      if (isFormValidationError(err)) {
        scrollToFirstFormError(form, err)
        return
      }
      throw err
    }

    try {
      const created = await organizationService.create(values)
      message.success(t('organizations.messages.create_success'))
      form.resetFields()
      setResult(created)
      onSuccess()
    } catch (err: unknown) {
      message.error(translateApiError(err, t('organizations.messages.create_error')))
    }
  }

  // Locked around the validation too: the slug check makes it take a while.
  const [lockedOk, submitting] = useSubmitLock(handleOk)

  const handleCancel = () => {
    form.resetFields()
    onCancel()
  }

  const { markDirty, requestClose } = useDiscardGuard({ open, onDiscard: handleCancel })

  const handleCloseResult = () => {
    // Discard the temp password from state — it must never outlive this
    // one render, and is never persisted anywhere client-side.
    setResult(null)
  }

  return (
    <>
      <Modal
        title={t('organizations.create_modal_title')}
        open={open}
        onCancel={requestClose}
        onOk={lockedOk}
        confirmLoading={submitting}
        destroyOnHidden
      >
        <Form form={form} onValuesChange={markDirty} layout="vertical">
          <Form.Item
            name="name"
            label={t('organizations.name')}
            rules={[{ required: true, message: t('organizations.validation.name_required') }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="slug"
            label={<>{t('organizations.slug')} {slugHelp}</>}
            hasFeedback
            validateFirst
            rules={[
              { required: true, message: t('organizations.validation.slug_required') },
              { pattern: /^[a-z0-9-]+$/, message: t('organizations.validation.slug_invalid') },
              { validator: validateSlugAvailable },
            ]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="admin_username"
            label={t('organizations.admin_username')}
            rules={[
              { required: true, message: t('organizations.validation.admin_username_required') },
            ]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="admin_email"
            label={t('organizations.admin_email')}
            rules={[
              { required: true, message: t('organizations.validation.admin_email_required') },
              { type: 'email', message: t('organizations.validation.admin_email_invalid') },
            ]}
          >
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={t('organizations.temp_password_modal.title')}
        open={result !== null}
        onCancel={handleCloseResult}
        destroyOnHidden
        footer={[
          <Button key="close" type="primary" onClick={handleCloseResult}>
            {t('organizations.temp_password_modal.close_button')}
          </Button>,
        ]}
      >
        <Alert
          type="warning"
          showIcon
          title={t('organizations.temp_password_modal.warning')}
          style={{ marginBottom: 16 }}
        />
        <Paragraph>
          <Text strong>{t('organizations.temp_password_modal.label')}: </Text>
          <Text
            code
            copyable={{
              text: result?.temp_password,
              tooltips: [t('organizations.temp_password_modal.copy_button'), t('organizations.temp_password_modal.copy_success')],
            }}
          >
            {result?.temp_password}
          </Text>
        </Paragraph>
      </Modal>
    </>
  )
}

export default CreateOrganizationModal
