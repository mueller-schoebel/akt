/* eslint-disable jsdoc/require-jsdoc */
import React from 'react'
import type { ColumnsType } from 'antd/es/table'
import { EntityListActions } from '../../EntityListActions'
import type { DeleteDescription } from '@components/DeleteConfirm'

export interface UseEntityColumnsParams<TEntity extends { id: number | string }> {
  baseColumns: ColumnsType<TEntity>
  showActionsColumn: boolean
  entityNameSingular: string
  editMode?: 'modal' | 'inline' | 'custom'
  hideEditAction?: boolean
  hideDeleteAction?: boolean
  additionalActions?: (record: TEntity) => React.ReactNode
  describeDelete?: (record: TEntity) => DeleteDescription
  handleEdit: (record: TEntity) => void
  handleDelete: (id: TEntity['id']) => void
  t: (key: string, options?: Record<string, string>) => string
}

export function useEntityColumns<TEntity extends { id: number | string }>({
  baseColumns,
  showActionsColumn,
  entityNameSingular,
  editMode,
  hideEditAction,
  hideDeleteAction,
  additionalActions,
  describeDelete,
  handleEdit,
  handleDelete,
  t,
}: UseEntityColumnsParams<TEntity>): ColumnsType<TEntity> {
  if (!showActionsColumn) return baseColumns

  return [
    ...baseColumns,
    {
      title: t('entity_list.actions'),
      key: 'actions',
      width:
        (additionalActions ? 50 : 0) + (!hideEditAction ? 50 : 0) + (!hideDeleteAction ? 50 : 0),
      fixed: baseColumns.length > 5 ? ('right' as const) : undefined,
      render: function (_: unknown, record: TEntity) {
        return (
          <EntityListActions
            record={record}
            entityNameSingular={entityNameSingular}
            editMode={editMode}
            hideEditAction={hideEditAction}
            hideDeleteAction={hideDeleteAction}
            additionalActions={additionalActions}
            describeDelete={describeDelete}
            handleEdit={handleEdit}
            handleDelete={handleDelete}
            t={t}
          />
        )
      },
    },
  ]
}
