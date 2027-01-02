import { useTranslation } from 'react-i18next'
import { App, Card, FloatButton } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { useIsMobile } from '@shared/hooks'
import { EntityListHeader } from './EntityListHeader'
import { useEntityColumns } from './hooks/useEntityColumns'
import { EntityListFormModal } from './EntityListFormModal'
import { useEntityListData } from './hooks/useEntityListData'
import { useEntityTableSort } from './hooks/useEntityTableSort'
import { useEntityFormModal } from './hooks/useEntityFormModal'
import { useEntityListTracking } from './hooks/useEntityListTracking'
import { useEntityDelete } from './hooks/useEntityDelete'
import { EntityListContent } from './EntityListContent'
import type { EntityListProps } from './EntityList.types'

/**
 * EntityList - Renders a paginated table of entities with search, edit, delete, and custom actions.
 * @template TEntity - The type of entity being displayed.
 * @param props - Component props.
 * @returns React element.
 */
export function EntityList<TEntity extends { id: number | string }>(
  props: EntityListProps<TEntity>
) {
  const {
    title,
    entityNameSingular,
    entityNamePlural,
    description,
    icon,
    service,
    entitiesKey,
    urlKey = entitiesKey,
    columns: baseColumns,
    searchPlaceholder,
    shareSearch = false,
    FormComponent,
    formEntityPropName = 'entity',
    modalWidth = 520,
    editMode = 'modal',
    hideCreateButton = false,
    hideEditAction = false,
    hideDeleteAction = false,
    additionalActions,
    describeDelete,
    customFilters,
    defaultPageSize = 10,
    useYearFilter = false,
    currentYear,
    expandable,
    renderMobileCard,
    onCreateClick,
    onEditClick,
    onDeleteSuccess,
    onLoadComplete,
    formModalTitle,
  } = props
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const { isMobile } = useIsMobile()
  // Mobile card/FAB mode requires renderMobileCard, else the create button would vanish with no FAB.
  const isMobileCardMode = isMobile && !!renderMobileCard

  const { searchText, setSearchText, page, setPage, ...list } = useEntityListData<TEntity>({
    service,
    defaultPageSize,
    shareSearch,
    urlKey,
    columns: baseColumns,
    useYearFilter,
    currentYear,
    entitiesKey,
    entityNamePlural,
    onLoadComplete,
    refreshKey: props.refreshKey,
    t,
  })
  const { entities, total, loading, loadEntities, sortBy, sortOrder, setSort } = list
  const tracking = useEntityListTracking(entitiesKey, setPage, setSort)
  const handleSearch = function (val: string) {
    tracking.trackSearch(val)
    setSearchText(val)
    setPage(1)
  }
  const {
    isFormModalOpen,
    editingEntity,
    handleCreate,
    handleEdit,
    handleFormSuccess,
    handleModalCancel,
    getModalTitle,
  } = useEntityFormModal<TEntity>({
    editMode,
    entityNameSingular,
    entitiesKey,
    formModalTitle,
    loadEntities,
    onCreateClick,
    onEditClick,
    t,
  })
  const handleDelete = useEntityDelete<TEntity>({
    service,
    entityNameSingular,
    loadEntities,
    onDeleteSuccess,
    message,
    t,
  })
  const showActionsColumn = !hideEditAction || !hideDeleteAction || !!additionalActions
  const baseColumnsWithActions = useEntityColumns({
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
  })
  const { columns, handleTableChange, sortControl } = useEntityTableSort({
    columns: baseColumnsWithActions,
    sortBy,
    sortOrder,
    setSort: tracking.setSort,
    setPage: tracking.setPage,
  })
  const finalSearchPlaceholder =
    searchPlaceholder || t('entity_list.search_placeholder', { entity: entityNamePlural })

  return (
    <Card>
      <EntityListHeader
        icon={icon}
        title={title}
        description={description}
        hideCreateButton={hideCreateButton}
        entityNameSingular={entityNameSingular}
        finalSearchPlaceholder={finalSearchPlaceholder}
        customFilters={customFilters}
        currentYear={currentYear}
        handleCreate={handleCreate}
        handleSearch={handleSearch}
        initialSearch={searchText}
        isMobileCardMode={isMobileCardMode}
        t={t}
      />
      <EntityListContent<TEntity>
        isMobileCardMode={isMobileCardMode}
        entities={entities}
        renderMobileCard={renderMobileCard}
        entityNameSingular={entityNameSingular}
        entityNamePlural={entityNamePlural}
        editMode={editMode}
        hideEditAction={hideEditAction}
        hideDeleteAction={hideDeleteAction}
        additionalActions={additionalActions}
        describeDelete={describeDelete}
        handleEdit={handleEdit}
        handleDelete={handleDelete}
        t={t}
        columns={columns}
        loading={loading}
        handleTableChange={handleTableChange}
        sortControl={sortControl}
        page={page}
        setPage={tracking.setPage}
        defaultPageSize={defaultPageSize}
        total={total}
        expandable={expandable}
      />
      {editMode === 'modal' && FormComponent && (
        <EntityListFormModal
          title={getModalTitle()}
          open={isFormModalOpen}
          onCancel={handleModalCancel}
          width={modalWidth}
          FormComponent={FormComponent}
          formEntityPropName={formEntityPropName}
          editingEntity={editingEntity}
          onSuccess={handleFormSuccess}
        />
      )}
      {isMobileCardMode && !hideCreateButton && (
        <FloatButton
          icon={<PlusOutlined />}
          type="primary"
          onClick={handleCreate}
          tooltip={t('entity_list.new_entity', { entity: entityNameSingular })}
          aria-label={t('entity_list.new_entity', { entity: entityNameSingular })}
        />
      )}
    </Card>
  )
}
export default EntityList
