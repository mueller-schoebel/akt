/**
 * BulkGenerateModal Component
 * Asks how many blank tickets to create for a year and generates them.
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { App, Form, InputNumber, Modal, Typography } from 'antd'
import { HelpTooltip } from '@components/HelpTooltip'
import ticketService from '@shared/services/customer/ticketService'
import { translateApiError } from '@shared/utils'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

const { Paragraph } = Typography

// Upper bound only guards against a typo (e.g. 50000 instead of 500); the
// backend itself only requires count >= 1.
const MAX_TICKETS = 10000

/**
 * Props for BulkGenerateModal component.
 */
export interface BulkGenerateModalProps {
  open: boolean
  year: number
  onClose: () => void
  /** Called after tickets were created, with how many. */
  onGenerated: (created: number) => void
}

/**
 * BulkGenerateModal Component
 *
 * Blank tickets 1..N (each with its own claim_secret) can only be generated
 * once per year — the backend rejects a re-run with
 * `winning_number.bulk_already_generated`, shown translated here.
 * @param props - Component props.
 * @param props.open - Whether the modal is visible.
 * @param props.year - The year to generate tickets for.
 * @param props.onClose - Called when the modal should close.
 * @param props.onGenerated - Called with the created count after success.
 * @returns The bulk-generate modal.
 */
export function BulkGenerateModal({ open, year, onClose, onGenerated }: BulkGenerateModalProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [form] = Form.useForm<{ count: number }>()
  const [submitting, setSubmitting] = useState(false)

  const { markDirty, requestClose } = useDiscardGuard({
    open,
    /** Drops the input and closes. */
    onDiscard: () => {
      form.resetFields()
      onClose()
    },
  })

  /**
   * Generates the requested number of blank tickets.
   * @param values - Validated form values.
   * @param values.count - How many tickets to create.
   */
  const handleSubmit = async ({ count }: { count: number }) => {
    setSubmitting(true)
    try {
      const created = await ticketService.bulkGenerate(year, count)
      message.success(t('tickets.bulk.success', { count: created }))
      form.resetFields()
      onGenerated(created)
    } catch (error: unknown) {
      message.error(translateApiError(error, t('tickets.bulk.error')))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      title={t('tickets.bulk.title')}
      okText={t('tickets.bulk.submit')}
      onOk={() => form.submit()}
      onCancel={requestClose}
      confirmLoading={submitting}
      destroyOnHidden
    >
      <Paragraph type="secondary">{t('tickets.bulk.hint', { year })}</Paragraph>
      <Form
        form={form}
        onValuesChange={markDirty}
        layout="vertical"
        onFinish={handleSubmit}
        scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
      >
        <Form.Item
          name="count"
          label={
            <>
              {t('tickets.bulk.count_label')} <HelpTooltip helpKey="help.tickets.bulkCount" />
            </>
          }
          rules={[{ required: true, message: t('errors.winning_number.bulk_count_invalid') }]}
        >
          <InputNumber
            min={1}
            max={MAX_TICKETS}
            precision={0}
            style={{ width: '100%' }}
            autoFocus
          />
        </Form.Item>
      </Form>
    </Modal>
  )
}

export default BulkGenerateModal
