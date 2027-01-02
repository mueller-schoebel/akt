import { useState } from 'react'
import type { ReactNode, MouseEvent, KeyboardEvent } from 'react'
import { Card, Space } from 'antd'
import type { ExpandableConfig } from 'antd/es/table/interface'
import { EntityListActions } from '../EntityListActions'
import type { DeleteDescription } from '@components/DeleteConfirm'
import * as styles from './EntityCardList.styles'

/**
 * Render result for a single card showing compact and optional expanded content
 */
export interface EntityCardRenderResult {
  /** Content to display in the collapsed card */
  compact: ReactNode
  /** Optional content to display when expanded */
  expanded?: ReactNode
}

/**
 * Props for the EntityCardList component
 */
export interface EntityCardListProps<TEntity extends { id: number | string }> {
  /** Array of entities to display as cards */
  entities: TEntity[]
  /** Function to render card content for each entity */
  renderMobileCard: (record: TEntity) => EntityCardRenderResult
  /** Singular name of the entity (e.g., "item", "user") */
  entityNameSingular: string
  /** Edit mode for the entity list actions */
  editMode?: 'modal' | 'inline' | 'custom'
  /** Whether to hide the edit action button */
  hideEditAction?: boolean
  /** Whether to hide the delete action button */
  hideDeleteAction?: boolean
  /** Function to render additional custom actions for a record */
  additionalActions?: (record: TEntity) => ReactNode
  /** Names the record and consequence for the delete confirmation */
  describeDelete?: (record: TEntity) => DeleteDescription
  /** Callback when edit action is triggered */
  handleEdit: (record: TEntity) => void
  /** Callback when delete action is confirmed */
  handleDelete: (id: TEntity['id']) => void
  /** Table-style row expansion config; its `expandedRowRender`/`onExpand` are honoured per card */
  expandable?: ExpandableConfig<TEntity>
  /** Translation function */
  t: (key: string, options?: Record<string, string>) => string
}

/**
 * EntityCardList - Mobile (<768px) card-list replacement for EntityList's
 * desktop Table. One card per entity; tapping a card expands it to show
 * detail content plus the standard Edit/Delete actions.
 * @param props - Component props
 * @param props.entities - Array of entities to display as cards
 * @param props.renderMobileCard - Function to render card content for each entity
 * @param props.entityNameSingular - Singular name of the entity (e.g., "item", "user")
 * @param props.editMode - Edit mode for the entity list actions
 * @param props.hideEditAction - Whether to hide the edit action button
 * @param props.hideDeleteAction - Whether to hide the delete action button
 * @param props.additionalActions - Function to render additional custom actions for a record
 * @param props.describeDelete - Names the record and consequence for the delete confirmation
 * @param props.handleEdit - Callback when edit action is triggered
 * @param props.handleDelete - Callback when delete action is confirmed
 * @param props.expandable - Table-style row expansion config, honoured per card
 * @param props.t - Translation function
 * @returns The card list markup
 */
export function EntityCardList<TEntity extends { id: number | string }>({
  entities,
  renderMobileCard,
  entityNameSingular,
  editMode,
  hideEditAction,
  hideDeleteAction,
  additionalActions,
  describeDelete,
  handleEdit,
  handleDelete,
  expandable,
  t,
}: EntityCardListProps<TEntity>) {
  const [expandedId, setExpandedId] = useState<TEntity['id'] | null>(null)
  // A reload/pagination can drop the expanded entity — reset instead of pointing at a
  // card that no longer exists (and re-expanding it if the id ever comes back).
  const activeExpandedId = entities.some((entity) => entity.id === expandedId) ? expandedId : null
  if (expandedId !== null && activeExpandedId === null) {
    setExpandedId(null)
  }

  /**
   * Expands or collapses a card, notifying `expandable.onExpand` (e.g. to lazy-load details).
   * @param record - The toggled entity.
   */
  const toggle = (record: TEntity) => {
    const willExpand = activeExpandedId !== record.id
    setExpandedId(willExpand ? record.id : null)
    if (expandable?.rowExpandable?.(record) !== false) {
      expandable?.onExpand?.(willExpand, record)
    }
  }

  /**
   * Toggles a card from the keyboard (Enter / Space) — the compact area is a button.
   * @param event - The keydown event on the compact header.
   * @param record - The card's entity.
   */
  const handleToggleKey = (event: KeyboardEvent, record: TEntity) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      toggle(record)
    }
  }

  return (
    <Space orientation="vertical" size="small" style={styles.container}>
      {entities.map((record, index) => {
        const { compact, expanded } = renderMobileCard(record)
        const isExpanded = activeExpandedId === record.id

        return (
          <Card
            key={record.id}
            size="small"
            style={styles.card}
            onClick={() => toggle(record)}
          >
            <div
              role="button"
              tabIndex={0}
              aria-expanded={isExpanded}
              onKeyDown={(event) => handleToggleKey(event, record)}
            >
              {compact}
            </div>
            {isExpanded && (
              <div
                style={styles.expandedBody}
                onClick={(event: MouseEvent) => event.stopPropagation()}
              >
                {expanded}
                {expandable?.expandedRowRender?.(record, index, 0, true)}
                <div style={styles.actionsRow}>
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
                </div>
              </div>
            )}
          </Card>
        )
      })}
    </Space>
  )
}

export default EntityCardList
