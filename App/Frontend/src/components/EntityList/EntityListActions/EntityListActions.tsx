/* eslint-disable jsdoc/require-jsdoc */
import React from 'react'
import { Space, Button, Popconfirm } from 'antd'
import { EditOutlined, DeleteOutlined } from '@ant-design/icons'
import { HelpTooltip } from '@components/HelpTooltip'
import { withActionTooltips } from '../utils/withActionTooltips'

export interface EntityListActionsProps<TEntity extends { id: number | string }> {
  record: TEntity
  entityNameSingular: string
  editMode?: 'modal' | 'inline' | 'custom'
  hideEditAction?: boolean
  hideDeleteAction?: boolean
  additionalActions?: (record: TEntity) => React.ReactNode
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
          <Popconfirm
            title={t('entity_list.delete_confirm_title', { entity: entityNameSingular })}
            description={t('entity_list.delete_confirm_desc', {
              entity: entityNameSingular,
            })}
            onConfirm={function () {
              handleDelete(record.id)
            }}
            okText={t('entity_list.yes')}
            cancelText={t('entity_list.no')}
          >
            <Button
              type="text"
              danger
              icon={<DeleteOutlined />}
              aria-label={t('help.entityList.delete')}
            />
          </Popconfirm>
        </HelpTooltip>
      )}
    </Space>
  )
}
