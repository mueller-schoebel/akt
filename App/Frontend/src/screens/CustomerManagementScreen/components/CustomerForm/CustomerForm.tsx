/**
 * CustomerForm Component
 * Form for creating and editing customers
 */

import { useEffect } from 'react'
import { Form, Input, App } from 'antd'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { useFormTracking, useMarkDirty } from '@shared/hooks'
import { customerService } from '@shared/services/customer'
import { HelpTooltip } from '@components/HelpTooltip'
import { FormActionButtons } from '@shared/components/FormActionButtons'
import { translateApiError } from '@shared/utils'
import { styles } from './CustomerForm.styles'
import type { Customer, CustomerFormData } from '@shared/types'

const { TextArea } = Input

interface CustomerFormProps {
  customer?: Customer
  onSuccess: () => void
  onCancel: () => void
}

/**
 * CustomerForm Component - Form for creating and editing customers
 * Handles customer data input and submission with validation
 * @param root0 - Component props
 * @param root0.customer - Optional customer to edit (if not provided, creates new customer)
 * @param root0.onSuccess - Callback when customer is successfully saved
 * @param root0.onCancel - Callback when user cancels form
 * @returns Form component with customer fields
 */
export default function CustomerForm({ customer, onSuccess, onCancel }: CustomerFormProps) {
  const { t } = useTranslation('shared')
  const [form] = Form.useForm()
  const markDirty = useMarkDirty()
  const tracking = useFormTracking('customers', customer ? 'edit' : 'create')
  const { message } = App.useApp()
  const isEditing = !!customer

  useEffect(() => {
    if (customer) {
      form.setFieldsValue({
        first_name: customer.first_name,
        last_name: customer.last_name,
        email: customer.email || '',
        phone: customer.phone || '',
        street: customer.street || '',
        city: customer.city || '',
        postal_code: customer.postal_code || '',
        notes: customer.notes || '',
      })
    } else {
      form.resetFields()
    }
  }, [customer, form])

  /**
   * Handles form submission and customer save
   * @param values - Customer form data to save
   * @returns Promise that resolves when customer is saved
   */
  const handleSubmit = async (values: CustomerFormData) => {
    try {
      if (isEditing && customer) {
        await customerService.updateCustomer(customer.id, values)
        message.success(t('customers.form.success_update'))
      } else {
        await customerService.createCustomer(values)
        message.success(t('customers.form.success_create'))
      }
      form.resetFields()
      onSuccess()
    } catch (error: unknown) {
      const errorMessage = translateApiError(error, t('customers.form.error_general'))
      message.error(errorMessage)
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
      <Form.Item
        label={t('customers.form.first_name_label')}
        name="first_name"
        rules={[
          { required: true, message: t('customers.form.first_name_required') },
          { min: 2, message: t('customers.form.first_name_min') },
          { max: 50, message: t('customers.form.first_name_max') },
        ]}
      >
        <Input placeholder={t('customers.form.first_name_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('customers.form.last_name_label')}
        name="last_name"
        rules={[
          { required: true, message: t('customers.form.last_name_required') },
          { min: 2, message: t('customers.form.last_name_min') },
          { max: 50, message: t('customers.form.last_name_max') },
        ]}
      >
        <Input placeholder={t('customers.form.last_name_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('customers.form.email_label')}
        name="email"
        rules={[
          { type: 'email', message: t('customers.form.email_invalid') },
          { max: 255, message: t('customers.form.email_max') },
        ]}
      >
        <Input placeholder={t('customers.form.email_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('customers.form.phone_label')}
        name="phone"
        rules={[{ max: 50, message: t('customers.form.phone_max') }]}
      >
        <Input placeholder={t('customers.form.phone_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('customers.form.street_label')}
        name="street"
        rules={[{ max: 100, message: t('customers.form.street_max') }]}
      >
        <Input placeholder={t('customers.form.street_placeholder')} />
      </Form.Item>

      <Form.Item
        label={t('customers.form.postal_code_label')}
        name="postal_code"
        rules={[{ pattern: /^\d{5}$/, message: t('customers.form.postal_code_invalid') }]}
      >
        <Input placeholder={t('customers.form.postal_code_placeholder')} maxLength={5} />
      </Form.Item>

      <Form.Item
        label={t('customers.form.city_label')}
        name="city"
        rules={[{ max: 50, message: t('customers.form.city_max') }]}
      >
        <Input placeholder={t('customers.form.city_placeholder')} />
      </Form.Item>

      <Form.Item
        label={
          <>
            {t('customers.form.notes_label')} <HelpTooltip helpKey="help.customers.notes" />
          </>
        }
        name="notes"
        rules={[{ max: 500, message: t('customers.form.notes_max') }]}
      >
        <TextArea
          rows={3}
          placeholder={t('customers.form.notes_placeholder')}
          maxLength={500}
          showCount
        />
      </Form.Item>

      <Form.Item style={styles.submitFormItem}>
        <FormActionButtons onCancel={onCancel} isEditing={isEditing} isLoading={submitting} />
      </Form.Item>
    </Form>
  )
}
