/* eslint-disable jsdoc/require-jsdoc */
import { useEffect } from 'react'
import { Modal, Form, Checkbox, Typography } from 'antd'
import type { TFunction } from 'i18next'
import type { User } from '@shared/types'
import { PERMISSION_FEATURES, PERMISSION_LEVELS, permissionKey } from '@shared/constants'
import { scrollToFirstFormError } from '@shared/utils'
import { CurrentPasswordField, useReauthField } from '@shared/components/CurrentPasswordField'
import { normalizeGrantKeys } from './utils/normalizeGrantKeys'
import { HelpTooltip } from '@components/HelpTooltip'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

export interface PermissionsModalProps {
  open: boolean
  user: User | null
  onCancel: () => void
  /** Rejects on an API error so the password field can react to re-auth errors. */
  onSubmit: (features: string[], currentPassword?: string) => Promise<void>
  t: TFunction
}

const rowStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(140px, 1fr) auto auto',
  columnGap: 16,
  alignItems: 'center',
  marginBottom: 8,
} as const

export function PermissionsModal({ open, user, onCancel, onSubmit, t }: PermissionsModalProps) {
  const [form] = Form.useForm()
  const { markDirty, requestClose } = useDiscardGuard({
    open,
    onDiscard: () => {
      form.resetFields()
      onCancel()
    },
  })
  const { forced, handleReauthError } = useReauthField(form, open)
  const selected = Form.useWatch('features', form) as string[] | undefined
  // A grant the user does not hold yet needs the caller's current password (#991).
  const held = new Set(user?.permissions ?? [])
  const needsReauth = (selected ?? []).some((key) => !held.has(key))

  useEffect(() => {
    if (open && user) {
      form.setFieldsValue({ features: user.permissions ?? [] })
    }
  }, [open, user, form])

  const handleOk = async () => {
    try {
      const values = await form.validateFields()
      await onSubmit(values.features ?? [], values.current_password)
    } catch (err) {
      // API error handled in parent; validation errors just need a scroll
      handleReauthError(err)
      scrollToFirstFormError(form, err)
    }
  }

  return (
    <Modal
      title={
        user
          ? t('users.permissions_modal_title', { username: user.username })
          : t('users.permissions_modal_title', { username: '' })
      }
      open={open}
      onCancel={requestClose}
      onOk={handleOk}
      destroyOnHidden
    >
      <Typography.Paragraph type="secondary">
        {t('users.permissions.levels_hint')}
      </Typography.Paragraph>
      <Form form={form} onValuesChange={markDirty} layout="vertical">
        <Form.Item
          name="features"
          normalize={(value: string[], previous: string[]) => normalizeGrantKeys(value, previous)}
        >
          <Checkbox.Group style={{ display: 'block' }}>
            {PERMISSION_FEATURES.map((feature) => {
              const featureLabel = t(`users.permissions.features.${feature}`)
              return (
                <div key={feature} style={rowStyle}>
                  <Typography.Text>
                    {featureLabel}{' '}
                    {feature === 'reports' && (
                      <HelpTooltip helpKey="help.users.permissionReports" />
                    )}
                  </Typography.Text>
                  {PERMISSION_LEVELS.map((level) => {
                    const key = permissionKey(feature, level)
                    const levelLabel = t(`users.permissions.levels.${level}`)
                    return (
                      <Checkbox key={key} value={key} aria-label={`${featureLabel}: ${levelLabel}`}>
                        {levelLabel}
                      </Checkbox>
                    )
                  })}
                </div>
              )
            })}
          </Checkbox.Group>
        </Form.Item>
        {(needsReauth || forced) && (
          <CurrentPasswordField t={t} hint={t('users.reauth.permissions_hint')} />
        )}
      </Form>
    </Modal>
  )
}
