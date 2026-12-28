/**
 * FormActionButtons Component
 * Reusable button group for form submit/cancel actions
 * Dumb component - accepts all state as props
 */

import { useTranslation } from 'react-i18next'
import { Button, Space } from 'antd'
import { SaveOutlined, CloseOutlined } from '@ant-design/icons'

/**
 * FormActionButtonsProps - Props for FormActionButtons component
 */
export interface FormActionButtonsProps {
  onCancel: () => void
  isLoading?: boolean
  isEditing?: boolean
  createLabel?: string
  updateLabel?: string
  cancelLabel?: string
  showIcon?: boolean
}

/**
 * FormActionButtons - Reusable button group for form submit/cancel actions
 * Dumb component that accepts all state as props
 * @param root0 - Component props
 * @param root0.onCancel - Callback when cancel button is clicked
 * @param root0.isLoading - Whether form is currently loading/submitting
 * @param root0.isEditing - Whether form is in edit mode (changes button label)
 * @param root0.createLabel - Label for create/submit button
 * @param root0.updateLabel - Label for update button when editing
 * @param root0.cancelLabel - Label for cancel button
 * @param root0.showIcon - Whether to show icons on buttons
 * @returns Button group with submit and cancel actions
 */
export function FormActionButtons({
  onCancel,
  isLoading = false,
  isEditing = false,
  createLabel,
  updateLabel,
  cancelLabel,
  showIcon = false,
}: FormActionButtonsProps) {
  const { t } = useTranslation('shared')
  const finalCreateLabel = createLabel || t('common.create')
  const finalUpdateLabel = updateLabel || t('common.update')
  const finalCancelLabel = cancelLabel || t('common.cancel')

  return (
    <Space>
      <Button
        type="primary"
        htmlType="submit"
        icon={showIcon ? <SaveOutlined /> : undefined}
        loading={isLoading}
      >
        {isEditing ? finalUpdateLabel : finalCreateLabel}
      </Button>
      <Button icon={showIcon ? <CloseOutlined /> : undefined} onClick={onCancel}>
        {finalCancelLabel}
      </Button>
    </Space>
  )
}
