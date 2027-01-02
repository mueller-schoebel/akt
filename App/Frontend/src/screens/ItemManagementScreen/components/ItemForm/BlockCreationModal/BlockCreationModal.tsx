/* eslint-disable jsdoc/require-param, jsdoc/require-returns */
import { useEffect } from 'react'
import { Form, Input, InputNumber, Modal, Space, Button, App, Row, Col } from 'antd'
import { SaveOutlined, CloseOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { blockService } from '@shared/services/block'
import { translateApiError } from '@shared/utils'
import { useFormTracking } from '@shared/hooks'
import { HelpTooltip } from '@components/HelpTooltip'
import { styles } from './BlockCreationModal.styles'
import type { Block } from '@shared/types/block'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

const startDayHelp = <HelpTooltip helpKey="help.blocks.startDay" />
const endDayHelp = <HelpTooltip helpKey="help.blocks.endDay" />

interface BlockCreationModalProps {
  /** Whether modal is open */
  open: boolean
  /** Callback when modal is closed (regardless of success) */
  onClose: () => void
  /** Callback after successful block creation / update */
  onSuccess: (block: Block) => void
  /**
   * Current list of blocks (for updating). Omit when the caller doesn't
   * need the created/updated block reflected back into a local list.
   */
  blocks?: Block[]
  /** Callback to update blocks list */
  onBlocksChange?: (blocks: Block[]) => void
  /** Optional block to edit. If provided, the modal acts in edit mode. */
  blockToEdit?: Block | null
  /** Period offered for a new block; defaults to the whole calendar. */
  defaultStartDay?: number
  defaultEndDay?: number
}

/**
 * BlockCreationModal - Modal for creating and editing blocks
 */
export function BlockCreationModal({
  open,
  onClose,
  onSuccess,
  blocks = [],
  onBlocksChange,
  blockToEdit = null,
  defaultStartDay = 1,
  defaultEndDay = 24,
}: BlockCreationModalProps) {
  const { t } = useTranslation('shared')
  const [form] = Form.useForm()
  const { message } = App.useApp()
  const tracking = useFormTracking('blocks', blockToEdit ? 'edit' : 'create', open)

  // Populate form values when open state or blockToEdit changes
  useEffect(() => {
    if (open) {
      if (blockToEdit) {
        form.setFieldsValue({
          name: blockToEdit.name,
          start_day: blockToEdit.start_day,
          end_day: blockToEdit.end_day,
        })
      } else {
        form.setFieldsValue({
          name: '',
          start_day: defaultStartDay,
          end_day: defaultEndDay,
        })
      }
    }
  }, [open, blockToEdit, defaultStartDay, defaultEndDay, form])

  /** Handles form submission to create or update a block */
  const handleSubmit = async (values: { name: string; start_day: number; end_day: number }) => {
    if (values.start_day > values.end_day) {
      message.error(t('items.block_modal.period_invalid'))
      return
    }

    try {
      if (blockToEdit) {
        const updatedBlock = await blockService.updateBlock(blockToEdit.id, values)
        message.success(t('items.block_modal.success_update'))
        const updatedBlocks = blocks.map((b) => (b.id === blockToEdit.id ? updatedBlock : b))
        onBlocksChange?.(updatedBlocks)

        tracking.trackSubmitted()
        handleClose()
        onSuccess(updatedBlock)
      } else {
        const newBlock = await blockService.createBlock(values)
        message.success(t('items.block_modal.success_create'))
        const updatedBlocks = [...blocks, newBlock]
        onBlocksChange?.(updatedBlocks)

        tracking.trackSubmitted()
        handleClose()
        onSuccess(newBlock)
      }
    } catch (error: unknown) {
      const defaultError = blockToEdit
        ? t('items.block_modal.error_update')
        : t('items.block_modal.error_create')
      const errorMessage = translateApiError(error, defaultError)
      message.error(errorMessage)
    }
  }

  const [lockedSubmit, loading] = useSubmitLock(handleSubmit)

  /** Closes the modal and resets the form to initial state */
  const handleClose = () => {
    form.resetFields()
    onClose()
  }

  /** Reports the abandoned form, then closes. */
  const handleCancel = () => {
    tracking.trackAbandoned()
    handleClose()
  }

  const { markDirty, requestClose } = useDiscardGuard({ open, onDiscard: handleCancel })

  return (
    <Modal
      title={blockToEdit ? t('items.block_modal.title_edit') : t('items.block_modal.title')}
      open={open}
      onCancel={requestClose}
      footer={null}
      destroyOnHidden
    >
      <Form
        form={form}
        name="block"
        onValuesChange={markDirty}
        layout="vertical"
        onFinish={lockedSubmit}
        onFinishFailed={tracking.onFinishFailed}
        autoComplete="off"
        scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
      >
        <Form.Item
          label={t('items.block_modal.name_label')}
          name="name"
          rules={[
            { required: true, message: t('items.block_modal.name_required') },
            { max: 100, message: t('items.block_modal.name_max') },
          ]}
        >
          <Input placeholder={t('items.block_modal.name_placeholder')} maxLength={100} />
        </Form.Item>

        <Row gutter={16}>
          <Col xs={24} sm={12}>
            <Form.Item
              label={
                <>
                  {t('items.block_modal.start_day_label')} {startDayHelp}
                </>
              }
              name="start_day"
              rules={[{ required: true, message: t('items.block_modal.start_day_required') }]}
            >
              <InputNumber min={1} max={24} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
          <Col xs={24} sm={12}>
            <Form.Item
              label={
                <>
                  {t('items.block_modal.end_day_label')} {endDayHelp}
                </>
              }
              name="end_day"
              rules={[{ required: true, message: t('items.block_modal.end_day_required') }]}
            >
              <InputNumber min={1} max={24} style={{ width: '100%' }} />
            </Form.Item>
          </Col>
        </Row>

        <Form.Item style={styles.submitFormItem}>
          <Space>
            <Button type="primary" htmlType="submit" icon={<SaveOutlined />} loading={loading}>
              {blockToEdit ? t('common.save') : t('common.create')}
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
