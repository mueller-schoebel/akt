/* eslint-disable jsdoc/require-jsdoc */
import React from 'react'
import { ResponsiveModal } from '@components/ResponsiveModal'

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
  return (
    <ResponsiveModal title={title} open={open} onCancel={onCancel} footer={null} width={width} destroyOnHidden={true}>
      <FormComponent
        {...{ [formEntityPropName]: editingEntity }}
        onSuccess={onSuccess}
        onCancel={onCancel}
      />
    </ResponsiveModal>
  )
}
