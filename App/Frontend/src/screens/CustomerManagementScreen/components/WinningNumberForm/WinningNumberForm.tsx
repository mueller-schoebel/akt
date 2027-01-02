/**
 * WinningNumberForm Component
 * Form for adding winning numbers to a customer
 */

import { Form, InputNumber, App } from 'antd'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { useFormTracking } from '@shared/hooks'
import { customerService } from '@shared/services/customer'
import { HelpTooltip } from '@components/HelpTooltip'
import { FormActionButtons } from '@shared/components/FormActionButtons'
import { useYear } from '@shared/context'
import { translateApiError, eventBus, EVENTS } from '@shared/utils'
import { styles } from './WinningNumberForm.styles'
import type { WinningNumberFormData } from '@shared/types'

interface WinningNumberFormProps {
  customerId: number
  onSuccess: () => void
  onCancel: () => void
}

/**
 * WinningNumberForm Component - Form for adding winning numbers to a customer
 * @param root0 - Component props
 * @param root0.customerId - ID of the customer to add winning numbers for
 * @param root0.onSuccess - Callback when winning number is successfully added
 * @param root0.onCancel - Callback when form is cancelled
 * @returns Form component with winning number input fields
 */
// fallow-ignore-next-line unused-export
export default function WinningNumberForm({
  customerId,
  onSuccess,
  onCancel,
}: WinningNumberFormProps) {
  const { t } = useTranslation('shared')
  const [form] = Form.useForm()
  const tracking = useFormTracking('winning_numbers', 'create')
  const { currentYear } = useYear()
  const { message } = App.useApp() // Use hook-based message API instead of static

  // Update year field when currentYear changes
  useEffect(() => {
    form.setFieldsValue({ year: currentYear })
  }, [currentYear, form])

  /**
   * Handles form submission and winning number creation
   * @param values - Winning number form data to submit
   * @returns Promise that resolves when winning number is created
   */
  const handleSubmit = async (values: WinningNumberFormData) => {
    try {
      await customerService.addWinningNumber(customerId, values)
      message.success(t('customers.winning_number_form.success_add'))
      form.resetFields()
      // Reset to current year after form reset
      form.setFieldsValue({ year: currentYear })
      eventBus.emit(EVENTS.WINNING_NUMBER_ADDED, { customerId, year: values.year })
      onSuccess()
    } catch (error: unknown) {
      console.error('Error adding winning number:', error)
      const errorMessage = translateApiError(error, t('customers.form.error_general'))
      message.error(errorMessage, 5) // Show for 5 seconds
    }
  }

  const [lockedSubmit, submitting] = useSubmitLock(handleSubmit)

  return (
    <Form
      form={form}
      layout="vertical"
      onFinish={lockedSubmit}
      onFinishFailed={tracking.onFinishFailed}
      initialValues={{ year: currentYear }}
      autoComplete="off"
      scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
    >
      <Form.Item
        label={
          <>
            {t('customers.winning_number_form.winning_number_label')}{' '}
            <HelpTooltip helpKey="help.customers.winningNumber" />
          </>
        }
        name="number"
        rules={[
          { required: true, message: t('customers.winning_number_form.winning_number_required') },
          {
            type: 'number',
            min: 1,
            message: t('customers.winning_number_form.winning_number_min'),
          },
        ]}
      >
        <InputNumber
          style={styles.winningNumberSelect}
          placeholder={t('customers.winning_number_form.winning_number_placeholder')}
          min={1}
        />
      </Form.Item>

      <Form.Item
        label={
          <>
            {t('customers.winning_number_form.year_label')}{' '}
            <HelpTooltip helpKey="help.customers.winningNumberYear" />
          </>
        }
        name="year"
        rules={[
          { required: true, message: t('customers.winning_number_form.year_required') },
          {
            type: 'number',
            min: 2000,
            max: 2100,
            message: t('customers.winning_number_form.year_invalid'),
          },
        ]}
      >
        <InputNumber
          style={styles.customerSelect}
          placeholder={t('customers.winning_number_form.year_placeholder', { year: currentYear })}
          min={2000}
          max={2100}
        />
      </Form.Item>

      <Form.Item style={styles.submitFormItem}>
        <FormActionButtons
          onCancel={onCancel}
          isLoading={submitting}
          createLabel={t('common.add')}
          updateLabel={t('common.update')}
        />
      </Form.Item>
    </Form>
  )
}
