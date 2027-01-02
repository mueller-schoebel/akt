/* eslint-disable jsdoc/require-jsdoc */
import React from 'react'
import { ResponsiveModal } from '@components/ResponsiveModal'
import { DiscardGuardContext, useDiscardGuard } from '@shared/hooks/useDiscardGuard'

export interface EntityListFormModalProps<TEntity> {
  title: string
  open: boolean
  onCancel: () => void
  width: number
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  FormComponent: React.ComponentType<any>
  formEntityPropName: string
  editingEntity?: TEntity
  onSuccess: () => void
}

export function EntityListFormModal<TEntity>({
  title,
  open,
  onCancel,
  width,
  FormComponent,
  formEntityPropName,
  editingEntity,
  onSuccess,
}: EntityListFormModalProps<TEntity>) {
  const { markDirty, requestClose } = useDiscardGuard({ open, onDiscard: onCancel })

  return (
    <ResponsiveModal title={title} open={open} onCancel={requestClose} footer={null} width={width} destroyOnHidden={true}>
      <DiscardGuardContext.Provider value={markDirty}>
        <FormComponent
          {...{ [formEntityPropName]: editingEntity }}
          onSuccess={onSuccess}
          onCancel={requestClose}
        />
      </DiscardGuardContext.Provider>
    </ResponsiveModal>
  )
}
