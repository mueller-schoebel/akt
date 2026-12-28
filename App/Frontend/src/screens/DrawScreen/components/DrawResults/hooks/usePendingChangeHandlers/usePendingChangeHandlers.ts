import { App } from 'antd'
import type { TFunction } from 'i18next'
import { drawService } from '@shared/services/draw'
import { translateApiError } from '@shared/utils'
import type { DrawResult } from '@shared/types/draw'
import { applyAssignmentUpdate } from '../../utils/applyAssignmentUpdate'

/**
 * Accept/reject handlers for a DrawAssignment's pending_change_request (HAP-24).
 * @param latestDraw - The current draw result, or null.
 * @param setLatestDraw - Setter for the current draw result.
 * @param t - Translation function, passed in from the calling component.
 * @returns The accept/reject handlers.
 */
export function usePendingChangeHandlers(
  latestDraw: DrawResult | null,
  setLatestDraw: (draw: DrawResult | null) => void,
  t: TFunction
) {
  const { message } = App.useApp()

  /**
   * Accepts and applies one assignment's pending change request.
   * @param assignmentId - The DrawAssignment's id.
   */
  const handleAcceptChange = async (assignmentId: number) => {
    try {
      const updated = await drawService.acceptPendingChange(assignmentId)
      setLatestDraw(applyAssignmentUpdate(latestDraw, updated))
      message.success(t('draw.results.change_accepted'))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('draw.results.save_error')))
    }
  }

  /**
   * Rejects (discards) one assignment's pending change request.
   * @param assignmentId - The DrawAssignment's id.
   */
  const handleRejectChange = async (assignmentId: number) => {
    try {
      const updated = await drawService.rejectPendingChange(assignmentId)
      setLatestDraw(applyAssignmentUpdate(latestDraw, updated))
      message.success(t('draw.results.change_rejected'))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('draw.results.save_error')))
    }
  }

  return { handleAcceptChange, handleRejectChange }
}

export default usePendingChangeHandlers
