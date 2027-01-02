import type { ReactNode } from 'react'
import { Table, Pagination, Spin } from 'antd'
import type { TableProps } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { ExpandableConfig } from 'antd/es/table/interface'
import type { TFunction } from 'i18next'
import { EntityCardList } from '../EntityCardList'
import type { DeleteDescription } from '@components/DeleteConfirm'
import { EntityCardSortSelect } from '../EntityCardSortSelect'
import type { EntityCardSortControl } from '../EntityCardSortSelect'
import type { EntityCardRenderResult } from '../EntityCardList'
import { styles } from './EntityListContent.styles'

/**
 * Props for EntityListContent
 * @template TEntity - The entity type with required id property
 */
export interface EntityListContentProps<TEntity extends { id: number | string }> {
  /** Whether to render EntityCardList + mobile Pagination instead of Table */
  isMobileCardMode: boolean
  /** Array of entities to display */
  entities: TEntity[]
  /** Renders each entity as a card; required when isMobileCardMode is true */
  renderMobileCard?: (record: TEntity) => EntityCardRenderResult
  /** Singular name of the entity (e.g., "item", "user") */
  entityNameSingular: string
  /** Plural name of the entity, used in the Table's total-count label */
  entityNamePlural: string
  /** Edit mode for row actions */
  editMode?: 'modal' | 'inline'
  /** Whether to hide the edit action */
  hideEditAction?: boolean
  /** Whether to hide the delete action */
  hideDeleteAction?: boolean
  /** Renders additional custom row actions */
  additionalActions?: (record: TEntity) => ReactNode
  /** Names the record and consequence for the delete confirmation */
  describeDelete?: (record: TEntity) => DeleteDescription
  /** Callback when edit action is triggered */
  handleEdit: (record: TEntity) => void
  /** Callback when delete action is confirmed */
  handleDelete: (id: TEntity['id']) => void
  /** Translation function */
  t: TFunction
  /** Table columns (desktop path only) */
  columns: ColumnsType<TEntity>
  /** Table loading state */
  loading: boolean
  /** Table onChange handler (sorting) */
  handleTableChange: TableProps<TEntity>['onChange']
  /** Sort state and setter, used by the mobile sort select */
  sortControl: EntityCardSortControl
  /** Current page (1-indexed) */
  page: number
  /** Page-change handler, shared by Table and the mobile Pagination */
  setPage: (page: number) => void
  /** Page size */
  defaultPageSize: number
  /** Total entity count across all pages */
  total: number
  /** Table row expandable config */
  expandable?: ExpandableConfig<TEntity>
}

/**
 * EntityListContent - Renders either the desktop Table or, on mobile once a
 * screen has supplied renderMobileCard, EntityCardList plus a standalone
 * Pagination control.
 * @param props - Component props
 * @param props.isMobileCardMode - Whether to render EntityCardList + mobile Pagination instead of Table
 * @param props.entities - Array of entities to display
 * @param props.renderMobileCard - Renders each entity as a card; required when isMobileCardMode is true
 * @param props.entityNameSingular - Singular name of the entity (e.g., "item", "user")
 * @param props.entityNamePlural - Plural name of the entity, used in the Table's total-count label
 * @param props.editMode - Edit mode for row actions
 * @param props.hideEditAction - Whether to hide the edit action
 * @param props.hideDeleteAction - Whether to hide the delete action
 * @param props.additionalActions - Renders additional custom row actions
 * @param props.describeDelete - Names the record and consequence for the delete confirmation
 * @param props.handleEdit - Callback when edit action is triggered
 * @param props.handleDelete - Callback when delete action is confirmed
 * @param props.t - Translation function
 * @param props.columns - Table columns (desktop path only)
 * @param props.loading - Table loading state
 * @param props.handleTableChange - Table onChange handler (sorting)
 * @param props.sortControl - Sort state and setter, used by the mobile sort select
 * @param props.page - Current page (1-indexed)
 * @param props.setPage - Page-change handler, shared by Table and the mobile Pagination
 * @param props.defaultPageSize - Page size
 * @param props.total - Total entity count across all pages
 * @param props.expandable - Table row expandable config
 * @returns The list content markup
 */
export function EntityListContent<TEntity extends { id: number | string }>({
  isMobileCardMode,
  entities,
  renderMobileCard,
  entityNameSingular,
  entityNamePlural,
  editMode,
  hideEditAction,
  hideDeleteAction,
  additionalActions,
  describeDelete,
  handleEdit,
  handleDelete,
  t,
  columns,
  loading,
  handleTableChange,
  sortControl,
  page,
  setPage,
  defaultPageSize,
  total,
  expandable,
}: EntityListContentProps<TEntity>) {
  if (isMobileCardMode && renderMobileCard) {
    return (
      <Spin spinning={Boolean(loading)}>
        <EntityCardSortSelect columns={columns} sortControl={sortControl} t={t} />
        <EntityCardList<TEntity>
          entities={entities}
          renderMobileCard={renderMobileCard}
          entityNameSingular={entityNameSingular}
          editMode={editMode}
          hideEditAction={hideEditAction}
          hideDeleteAction={hideDeleteAction}
          additionalActions={additionalActions}
          describeDelete={describeDelete}
          handleEdit={handleEdit}
          handleDelete={handleDelete}
          expandable={expandable}
          t={t}
        />
        <div style={styles.mobilePagination}>
          <Pagination
            current={page}
            pageSize={defaultPageSize}
            total={total}
            showSizeChanger={false}
            onChange={setPage}
          />
        </div>
      </Spin>
    )
  }

  return (
    <Table
      columns={columns}
      dataSource={entities}
      rowKey="id"
      loading={loading}
      onChange={handleTableChange}
      pagination={{
        current: page,
        pageSize: defaultPageSize,
        total: total,
        showSizeChanger: false,
        showTotal: function (tot) {
          return t('entity_list.total_count', { total: tot, entity: entityNamePlural })
        },
      }}
      scroll={{ x: 'max-content' }}
      expandable={expandable}
    />
  )
}

export default EntityListContent
