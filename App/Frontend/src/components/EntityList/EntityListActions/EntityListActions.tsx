/* eslint-disable jsdoc/require-jsdoc */
import React from 'react'
import { Space, Button } from 'antd'
import { EditOutlined, DeleteOutlined } from '@ant-design/icons'
import { HelpTooltip } from '@components/HelpTooltip'
import { DeleteConfirm, type DeleteDescription } from '@components/DeleteConfirm'
import { withActionTooltips } from '../utils/withActionTooltips'

export interface EntityListActionsProps<TEntity extends { id: number | string }> {
  record: TEntity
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

export function EntityListActions<TEntity extends { id: number | string }>({
  record,
  entityNameSingular,
  editMode = 'modal',
  hideEditAction = false,
  hideDeleteAction = false,
  additionalActions,
  describeDelete,
  handleEdit,
  handleDelete,
  t,
}: EntityListActionsProps<TEntity>) {
  return (
    <Space size="small">
      {withActionTooltips(additionalActions?.(record))}
      {!hideEditAction && editMode === 'modal' && (
        <HelpTooltip helpKey="help.entityList.edit">
          <Button
            type="text"
            icon={<EditOutlined />}
            onClick={function () {
              handleEdit(record)
            }}
          />
        </HelpTooltip>
      )}
      {!hideDeleteAction && (
        <HelpTooltip helpKey="help.entityList.delete">
          <DeleteConfirm
            entity={entityNameSingular}
            {...describeDelete?.(record)}
            onConfirm={function () {
              handleDelete(record.id)
            }}
          >
            <Button
              type="text"
              danger
              icon={<DeleteOutlined />}
              aria-label={t('help.entityList.delete')}
            />
          </DeleteConfirm>
        </HelpTooltip>
      )}
    </Space>
  )
}
