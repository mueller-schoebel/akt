import type { ReactNode } from 'react'
import type { ColumnsType } from 'antd/es/table'
import type { ExpandableConfig } from 'antd/es/table/interface'
import type { EntityCardRenderResult } from './EntityCardList'
import type { DeleteDescription } from '@components/DeleteConfirm'

/**
 * EntityListResponse - Server response structure for paginated entity lists
 * @template TEntity - The entity type in the response
 */
export interface EntityListResponse<TEntity> {
  total: number
  page: number
  per_page: number
  total_pages: number
  [key: string]: TEntity[] | number
}

/** Sort direction as sent to the backend's `sort_order` query param. */
export type SortOrder = 'asc' | 'desc'

/**
 * EntityListService - Service interface for entity CRUD operations
 * @template TEntity - The entity type for operations
 */
export interface EntityListService<TEntity extends { id: number | string }> {
  getAll: (
    page: number,
    perPage: number,
    search?: string,
    year?: number,
    sortBy?: string,
    sortOrder?: SortOrder
  ) => Promise<EntityListResponse<TEntity>>
  delete: (id: TEntity['id']) => Promise<void>
}

/**
 * FormComponentProps - Props passed to the form component in EntityList
 */
export interface FormComponentProps {
  onSuccess: () => void
  onCancel: () => void
  [key: string]: unknown
}

/**
 * EntityListProps - Configuration props for the EntityList component
 * @template TEntity - The entity type with required id property
 */
export interface EntityListProps<TEntity extends { id: number | string }> {
  title: string
  entityNameSingular: string
  entityNamePlural: string
  description?: string | ((year?: number) => string)
  icon?: ReactNode
  service: EntityListService<TEntity>
  entitiesKey: string
  /** Prefix of this list's address parameters (#181); set it where two lists share `entitiesKey` */
  urlKey?: string
  columns: ColumnsType<TEntity>
  searchPlaceholder?: string
  /**
   * Puts the search term into the address, so a shared link carries it (#181). Off by
   * default: enable it only where a search term can never contain personal data.
   */
  shareSearch?: boolean
  FormComponent?: React.ComponentType<FormComponentProps>
  formEntityPropName?: string
  modalWidth?: number
  editMode?: 'modal' | 'inline'
  hideCreateButton?: boolean
  hideEditAction?: boolean
  hideDeleteAction?: boolean
  /** Names the record and what deleting it does, for the delete confirmation */
  describeDelete?: (record: TEntity) => DeleteDescription
  additionalActions?: (record: TEntity) => ReactNode
  customFilters?: ReactNode
  defaultPageSize?: number
  useYearFilter?: boolean
  currentYear?: number
  expandable?: ExpandableConfig<TEntity>
  /**
   * Renders each entity as a card below the md breakpoint (<768px),
   * replacing the Table. Omit to keep the desktop Table at every width
   * (the default — not every screen needs to migrate at once).
   */
  renderMobileCard?: (record: TEntity) => EntityCardRenderResult
  onCreateClick?: () => void
  onEditClick?: (record: TEntity) => void
  onDeleteSuccess?: () => void
  onLoadComplete?: () => void
  formModalTitle?: (isEditing: boolean) => string
  /**
   * Reloads the list whenever this value's identity changes — for callers
   * whose `service` reads client-side data that changes (e.g. DrawResults'
   * locally updated assignments), since a changed `service` alone
   * deliberately doesn't trigger a reload (AT-199).
   */
  refreshKey?: unknown
}
