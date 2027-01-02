/**
 * DonatorForm Component
 * Form for creating and editing donators, plus (when editing) logo upload.
 */

import { useEffect } from 'react'
import { Form, Input, App } from 'antd'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { LONG_ERROR_SECONDS } from '@shared/constants/app'
import { useFormTracking, useMarkDirty } from '@shared/hooks'
import { donatorService } from '@shared/services/donator'
import { HelpTooltip } from '@components/HelpTooltip'
import { FormActionButtons } from '@shared/components/FormActionButtons'
import { translateApiError } from '@shared/utils'
import { DonatorLogoControl, SingleDaySwitch } from './components'
import type { Donator, DonatorFormData } from '@shared/types/donator'

interface DonatorFormProps {
  donator?: Donator
  onSuccess: () => void
  onCancel: () => void
}

/**
 * DonatorForm Component - Form for creating and editing donators
 * @param root0 - Component props
 * @param root0.donator - Optional donator to edit (if not provided, creates new donator)
 * @param root0.onSuccess - Callback when donator is successfully saved
 * @param root0.onCancel - Callback when user cancels form
 * @returns Form component with donator fields
 */
export function DonatorForm({ donator, onSuccess, onCancel }: DonatorFormProps) {
  const { t } = useTranslation('shared')
  const [form] = Form.useForm()
  const markDirty = useMarkDirty()
  const tracking = useFormTracking('donators', donator ? 'edit' : 'create')
  const { message } = App.useApp()
  const isEditing = !!donator

  useEffect(() => {
    if (donator) {
      form.setFieldsValue({
        name: donator.name,
        street: donator.street || '',
        house_number: donator.house_number || '',
        city: donator.city || '',
        postal_code: donator.postal_code || '',
        phone: donator.phone || '',
        email: donator.email || '',
        notes: donator.notes || '',
        website_url: donator.website_url || '',
        raffle_items_on_single_day: donator.raffle_items_on_single_day,
      })
    } else {
      form.resetFields()
    }
  }, [donator, form])

  /**
   * Handles form submission and donator save
   * @param values - Donator form data to save
   * @returns Promise that resolves when donator is saved
   */
  const handleSubmit = async (values: DonatorFormData) => {
    const { raffle_items_on_single_day: singleDay = false, ...otherFields } = values
    // Sent only when changed, so a stale form cannot flip the switch back.
    const data = singleDay === (donator?.raffle_items_on_single_day ?? false) ? otherFields : values
    try {
      if (isEditing && donator) {
        const { removed_block_assignments: count = 0 } = await donatorService.updateDonator(
          donator.id,
          data
        )
        message.success(t('donators.form.success_update'))
        if (count > 0) message.info(t('items.form.single_block_removed', { count }))
      } else {
        await donatorService.createDonator(data)
        message.success(t('donators.form.success_create'))
      }
      form.resetFields()
      onSuccess()
    } catch (error: unknown) {
      message.error(translateApiError(error, t('customers.form.error_general')), LONG_ERROR_SECONDS)
    }
  }

  const [lockedSubmit, submitting] = useSubmitLock(handleSubmit)

  return (
    <Form
      form={form}
      onValuesChange={markDirty}
      layout="vertical"
      onFinish={lockedSubmit}
      onFinishFailed={tracking.onFinishFailed}
      autoComplete="off"
      scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
    >
      {isEditing && donator && (
        <Form.Item
          label={
            <>
              {t('donators.form.logo_label')} <HelpTooltip helpKey="help.donators.logo" />
            </>
          }
        >
          <DonatorLogoControl donator={donator} />
        </Form.Item>
      )}

      <Form.Item
        label={t('donators.form.name_label')}
        name="name"
        rules={[
          { required: true, message: t('donators.form.name_required') },
          { min: 2, message: t('donators.form.name_min') },
          { max: 100, message: t('donators.form.name_max') },
        ]}
      >
        <Input placeholder={t('donators.form.name_placeholder')} />
      </Form.Item>
      <Form.Item
        label={t('donators.form.street_label')}
        name="street"
        rules={[{ max: 100, message: t('donators.form.street_max') }]}
      >
        <Input placeholder={t('donators.form.street_placeholder')} />
      </Form.Item>
      <Form.Item
        label={t('donators.form.house_number_label')}
        name="house_number"
        rules={[{ max: 20, message: t('donators.form.house_number_max_limit') }]}
      >
        <Input placeholder={t('donators.form.house_number_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('donators.form.postal_code_label')}
        name="postal_code"
        rules={[{ pattern: /^\d{5}$/, message: t('donators.form.postal_code_invalid') }]}
      >
        <Input placeholder={t('donators.form.postal_code_placeholder')} maxLength={5} />
      </Form.Item>

      <Form.Item
        label={t('donators.form.city_label')}
        name="city"
        rules={[{ max: 100, message: t('donators.form.city_max') }]}
      >
        <Input placeholder={t('donators.form.city_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('donators.form.phone_label')}
        name="phone"
        rules={[{ max: 20, message: t('donators.form.phone_max') }]}
      >
        <Input placeholder={t('donators.form.phone_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('donators.form.email_label')}
        name="email"
        rules={[
          { type: 'email', message: t('donators.form.email_invalid') },
          { max: 120, message: t('donators.form.email_max') },
        ]}
      >
        <Input placeholder={t('donators.form.email_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('donators.form.website_url_label')}
        name="website_url"
        rules={[
          { type: 'url', message: t('donators.form.website_url_invalid') },
          { max: 255, message: t('donators.form.website_url_max') },
        ]}
      >
        <Input placeholder={t('donators.form.website_url_placeholder')} />
      </Form.Item>

      <Form.Item
        label={
          <>
            {t('donators.form.notes_label')} <HelpTooltip helpKey="help.donators.notes" />
          </>
        }
        name="notes"
        rules={[{ max: 2000, message: t('donators.form.notes_max') }]}
      >
        <Input.TextArea placeholder={t('donators.form.notes_placeholder')} rows={3} />
      </Form.Item>

      <SingleDaySwitch donator={donator} />

      <Form.Item>
        <FormActionButtons onCancel={onCancel} isEditing={isEditing} isLoading={submitting} />
      </Form.Item>
    </Form>
  )
}
