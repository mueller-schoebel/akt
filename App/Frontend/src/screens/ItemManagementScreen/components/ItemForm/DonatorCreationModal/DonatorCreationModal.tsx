/* eslint-disable jsdoc/require-param, jsdoc/require-returns */
import { useEffect } from 'react'
import { Form, Input, Modal, Space, Button, App } from 'antd'
import { SaveOutlined, CloseOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { donatorService } from '@shared/services/donator'
import { translateApiError } from '@shared/utils'
import { styles } from './DonatorCreationModal.styles'
import type { Donator } from '@shared/types/donator'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

interface DonatorCreationModalProps {
  /**
   * Whether modal is open
   */
  open: boolean
  /**
   * Callback when modal is closed (regardless of success)
   */
  onClose: () => void
  /**
   * Callback after successful donator creation, receiving the new donator
   */
  onSuccess: (donator: Donator) => void
  /**
   * Current list of donators
   */
  donators: Donator[]
  /**
   * Callback to update donators list
   */
  onDonatorsChange: (donators: Donator[]) => void
}

/**
 * DonatorCreationModal - Minimal quick-create modal for donators, used from
 * the item form so a forgotten donator doesn't require leaving the flow.
 * Only asks for the name; full address/contact details can be added later
 * via the Donator management screen.
 */
export function DonatorCreationModal({
  open,
  onClose,
  onSuccess,
  donators,
  onDonatorsChange,
}: DonatorCreationModalProps) {
  const { t } = useTranslation('shared')
  const [form] = Form.useForm()
  const { message } = App.useApp()

  useEffect(() => {
    if (open) form.setFieldsValue({ name: '' })
  }, [open, form])

  /**
   * Handles form submission to create a donator
   */
  const handleSubmit = async (values: { name: string }) => {
    try {
      const newDonator = await donatorService.createDonator(values)
      message.success(t('items.donator_modal.success_create'))
      onDonatorsChange([...donators, newDonator])
      handleClose()
      onSuccess(newDonator)
    } catch (error: unknown) {
      message.error(translateApiError(error, t('items.donator_modal.error_create')))
    }
  }

  const [lockedSubmit, loading] = useSubmitLock(handleSubmit)

  /**
   * Closes the modal and resets the form to initial state
   */
  const handleClose = () => {
    form.resetFields()
    onClose()
  }

  const { markDirty, requestClose } = useDiscardGuard({ open, onDiscard: handleClose })

  return (
    <Modal
      title={t('items.donator_modal.title')}
      open={open}
      onCancel={requestClose}
      footer={null}
      destroyOnHidden
    >
      <Form
        form={form}
        // Its own ids: the prize form around it has a field "name" too.
        name="donator_quick"
        onValuesChange={markDirty}
        layout="vertical"
        onFinish={lockedSubmit}
        autoComplete="off"
        scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
      >
        <Form.Item
          label={t('items.donator_modal.name_label')}
          name="name"
          rules={[
            { required: true, message: t('items.donator_modal.name_required') },
            { min: 2, message: t('items.donator_modal.name_min') },
            { max: 100, message: t('items.donator_modal.name_max') },
          ]}
        >
          <Input placeholder={t('items.donator_modal.name_placeholder')} maxLength={100} />
        </Form.Item>

        <Form.Item style={styles.submitFormItem}>
          <Space>
            <Button type="primary" htmlType="submit" icon={<SaveOutlined />} loading={loading}>
              {t('common.create')}
            </Button>
            <Button icon={<CloseOutlined />} onClick={requestClose}>
              {t('common.cancel')}
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </Modal>
  )
}
