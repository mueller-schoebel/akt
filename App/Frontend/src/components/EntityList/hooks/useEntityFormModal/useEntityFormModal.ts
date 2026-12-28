/* eslint-disable jsdoc/require-jsdoc */
import { useState } from 'react'
import type { TFunction } from 'i18next'
import { trackListForm } from '../../utils/entityListTracking'

export interface UseEntityFormModalParams<TEntity> {
  editMode?: 'modal' | 'inline'
  entityNameSingular: string
  /** The list's `entitiesKey`; selects the allowlisted form name for usability tracking. */
  entitiesKey: string
  formModalTitle?: (isEditing: boolean) => string
  loadEntities: () => void
  onCreateClick?: () => void
  onEditClick?: (record: TEntity) => void
  t: TFunction
}

export interface UseEntityFormModalResult<TEntity> {
  isFormModalOpen: boolean
  editingEntity: TEntity | undefined
  handleCreate: () => void
  handleEdit: (entity: TEntity) => void
  handleFormSuccess: () => void
  handleModalCancel: () => void
  getModalTitle: () => string
}

/**
 * Owns the create/edit form modal's open state and the entity currently
 * being edited, so `EntityList` doesn't have to hold this bookkeeping
 * inline alongside its data-fetching and rendering concerns.
 * @param root0 - Hook params.
 * @param root0.editMode - Whether edits open a modal ('modal') or are handled inline by the caller.
 * @param root0.entityNameSingular - Singular entity name, used in the default modal title.
 * @param root0.entitiesKey - The list's `entitiesKey`, used to report form open/submit/abandon events.
 * @param root0.formModalTitle - Optional override for the modal title.
 * @param root0.loadEntities - Reloads the list after a successful create/edit.
 * @param root0.onCreateClick - Optional callback fired when create is triggered.
 * @param root0.onEditClick - Optional callback fired when edit is triggered.
 * @param root0.t - Translation function.
 * @returns Modal state plus the handlers EntityList wires to its header, actions, and form modal.
 */
export function useEntityFormModal<TEntity>({
  editMode,
  entityNameSingular,
  entitiesKey,
  formModalTitle,
  loadEntities,
  onCreateClick,
  onEditClick,
  t,
}: UseEntityFormModalParams<TEntity>): UseEntityFormModalResult<TEntity> {
  const [isFormModalOpen, setIsFormModalOpen] = useState(false)
  const [editingEntity, setEditingEntity] = useState<TEntity | undefined>(undefined)

  const handleCreate = function () {
    setEditingEntity(undefined)
    setIsFormModalOpen(true)
    trackListForm(entitiesKey, 'form_opened', 'create')
    onCreateClick?.()
  }

  const handleEdit = function (entity: TEntity) {
    if (editMode === 'modal') {
      setEditingEntity(entity)
      setIsFormModalOpen(true)
      trackListForm(entitiesKey, 'form_opened', 'edit')
    }
    onEditClick?.(entity)
  }

  const handleFormSuccess = function () {
    trackListForm(entitiesKey, 'form_submitted', editingEntity ? 'edit' : 'create')
    setIsFormModalOpen(false)
    setEditingEntity(undefined)
    loadEntities()
  }

  const handleModalCancel = function () {
    trackListForm(entitiesKey, 'form_abandoned', editingEntity ? 'edit' : 'create')
    setIsFormModalOpen(false)
    setEditingEntity(undefined)
  }

  const getModalTitle = function () {
    if (formModalTitle) return formModalTitle(!!editingEntity)
    return editingEntity
      ? t('entity_list.edit_entity', { entity: entityNameSingular })
      : t('entity_list.new_entity', { entity: entityNameSingular })
  }

  return {
    isFormModalOpen,
    editingEntity,
    handleCreate,
    handleEdit,
    handleFormSuccess,
    handleModalCancel,
    getModalTitle,
  }
}
