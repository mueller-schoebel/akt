/**
 * ItemForm Component
 * Form for creating and editing items.
 */

import { Form, Row, Col, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { FormActionButtons } from '@shared/components/FormActionButtons'
import { DrawLockedAlert } from '@shared/components/DrawLockedAlert'
import { ItemFormSection } from './ItemFormSection'
import { BlockAssignmentTable } from './BlockAssignmentTable'
import { BlockCreationModal } from './BlockCreationModal'
import { DonatorCreationModal } from './DonatorCreationModal'
import { ItemFormFields } from './ItemFormFields'
import { SingleBlockSwitch } from './SingleBlockSwitch'
import { useItemForm } from './hooks/useItemForm'
import * as styles from './ItemForm.styles'
import type { Item } from '@shared/types/item'
import { useYear } from '@shared/context'
import { useAuth, useBlockLock, useFormTracking, useMarkDirty } from '@shared/hooks'

const { Text } = Typography

interface ItemFormProps {
  item?: Item
  onSuccess: () => void
  onCancel: () => void
}

/**
 * Form for creating and editing items, including their block assignments.
 * @param props - Component props.
 * @param props.item - The item being edited, or undefined when creating.
 * @param props.onSuccess - Called after a successful create/update.
 * @param props.onCancel - Called when the form is cancelled.
 * @returns The item form.
 */
export function ItemForm({ item, onSuccess, onCancel }: ItemFormProps) {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()
  const { user } = useAuth()
  const blockLock = useBlockLock()
  // Block rows live outside the antd form, so they report their changes themselves.
  const markDirty = useMarkDirty()
  const tracking = useFormTracking('items', item ? 'edit' : 'create')
  const {
    form,
    raffleStartDay,
    raffleEndDay,
    singleBlock,
    donatorSingleDay,
    existingAssignmentCount,
    loading,
    donators,
    setDonators,
    blocks,
    setBlocks,
    blockAssignments,
    maxQuantity,
    blockCreationRowKey,
    setBlockCreationRowKey,
    isDonatorModalOpen,
    setIsDonatorModalOpen,
    handleQuantityChange,
    handleAddBlockAssignment,
    handleRemoveBlockAssignment,
    handleBlockAssignmentChange,
    handleSubmit,
  } = useItemForm(item, currentYear, onSuccess)

  return (
    <Form
      form={form}
      onValuesChange={markDirty}
      layout="vertical"
      onFinish={handleSubmit}
      onFinishFailed={tracking.onFinishFailed}
      autoComplete="off"
      scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
    >
      <ItemFormFields
        donators={donators}
        handleQuantityChange={handleQuantityChange}
        onCreateDonatorClick={() => setIsDonatorModalOpen(true)}
        t={t}
        currency={user?.currency ?? 'EUR'}
      />

      <SingleBlockSwitch
        checked={singleBlock}
        donatorManaged={donatorSingleDay}
        existingAssignmentCount={existingAssignmentCount}
      />

      <Row gutter={16}>
        <Col span={24}>
          <div style={styles.blockAssignmentsSection}>
            <Text type="secondary">{t('items.form.year_label')}: </Text>
            <Text strong>{currentYear}</Text>
          </div>
        </Col>
      </Row>

      <ItemFormSection title={t('items.form.blocks_section_title')}>
        {singleBlock && !donatorSingleDay && (
          <Text type="secondary">{t('items.form.single_block_locked_notice')}</Text>
        )}
        {blockLock.hasDraw && (
          <DrawLockedAlert
            message={t('items.blocks_management.locked_banner', { year: blockLock.year })}
          />
        )}
        <BlockAssignmentTable
          disabled={singleBlock || donatorSingleDay}
          assignments={blockAssignments}
          blocks={blocks}
          maxQuantity={maxQuantity}
          onAdd={() => {
            markDirty()
            handleAddBlockAssignment()
          }}
          onUpdate={(...change) => {
            markDirty()
            handleBlockAssignmentChange(...change)
          }}
          onRemove={(key) => {
            markDirty()
            handleRemoveBlockAssignment(key)
          }}
          onCreateBlockClick={setBlockCreationRowKey}
          canCreateBlock={!blockLock.isLocked}
          raffleStartDay={raffleStartDay}
          raffleEndDay={raffleEndDay}
        />
      </ItemFormSection>

      <Form.Item style={styles.formItemNoMargin}>
        <FormActionButtons
          onCancel={onCancel}
          isLoading={loading}
          isEditing={!!item}
          showIcon={true}
        />
      </Form.Item>

      <BlockCreationModal
        open={blockCreationRowKey !== null}
        onClose={() => setBlockCreationRowKey(null)}
        onSuccess={(block) => {
          if (blockCreationRowKey) {
            markDirty()
            handleBlockAssignmentChange(blockCreationRowKey, 'block_id', block.id)
          }
        }}
        defaultStartDay={raffleStartDay ?? undefined}
        defaultEndDay={raffleEndDay ?? undefined}
        blocks={blocks}
        onBlocksChange={setBlocks}
      />

      <DonatorCreationModal
        open={isDonatorModalOpen}
        onClose={() => setIsDonatorModalOpen(false)}
        onSuccess={(newDonator) => {
          markDirty()
          form.setFieldsValue({ donator_id: newDonator.id })
        }}
        donators={donators}
        onDonatorsChange={setDonators}
      />
    </Form>
  )
}
export default ItemForm
