/* eslint-disable jsdoc/require-jsdoc */
import type { TFunction } from 'i18next'
import { isApiError, translateApiError } from '@shared/utils'
import type { EntityListService } from '../../EntityList.types'

export interface UseEntityDeleteParams<TEntity extends { id: number | string }> {
  service: EntityListService<TEntity>
  entityNameSingular: string
  loadEntities: () => void
  onDeleteSuccess?: () => void
  message: { success: (content: string) => void; error: (content: string) => void }
  t: TFunction
}

/**
 * Deletes an entity via the service, reloading the list and showing a
 * success/error message — split out of EntityList so the component body
 * stays focused on composing its child hooks and markup.
 * @param root0 - Hook params.
 * @param root0.service - EntityList's CRUD service, used for the delete call.
 * @param root0.entityNameSingular - Singular entity name, used in toast messages.
 * @param root0.loadEntities - Reloads the list after a successful or partly done delete.
 * @param root0.onDeleteSuccess - Optional callback fired after a successful delete.
 * @param root0.message - AntD's `App.useApp().message` instance for toasts.
 * @param root0.t - Translation function.
 * @returns The delete handler EntityList wires to its row actions.
 */
export function useEntityDelete<TEntity extends { id: number | string }>({
  service,
  entityNameSingular,
  loadEntities,
  onDeleteSuccess,
  message,
  t,
}: UseEntityDeleteParams<TEntity>): (id: TEntity['id']) => Promise<void> {
  return async function handleDelete(id: TEntity['id']) {
    try {
      await service.delete(id)
      message.success(t('entity_list.delete_success', { entity: entityNameSingular }))
      loadEntities()
      onDeleteSuccess?.()
    } catch (error: unknown) {
      message.error(
        translateApiError(error, t('entity_list.delete_failed', { entity: entityNameSingular }))
      )
      // Partly done: the customer may already be anonymized, so the row is stale.
      if (isApiError(error) && error.errorCode === 'customer_account.release_pending') {
        loadEntities()
      }
    }
  }
}
