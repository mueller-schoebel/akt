/**
 * Banner above the draw results announcing open customer change requests
 * (HAP-44), with a shortcut to filter the table down to them.
 */

import { Alert, Button } from 'antd'
import type { TFunction } from 'i18next'

/** Props for {@link PendingChangeRequestsAlert}. */
export interface PendingChangeRequestsAlertProps {
  count: number
  filterActive: boolean
  onShow: () => void
  t: TFunction
}

/**
 * Renders a warning alert with the number of open change requests.
 * @param props - Component props.
 * @param props.count - Number of assignments with an open change request.
 * @param props.filterActive - Whether the table is already filtered to them (hides the button).
 * @param props.onShow - Called to filter the table to open change requests.
 * @param props.t - Translation function, passed in from the calling component.
 * @returns The alert, or null when there are no open requests.
 */
export function PendingChangeRequestsAlert({
  count,
  filterActive,
  onShow,
  t,
}: PendingChangeRequestsAlertProps) {
  if (count === 0) return null

  return (
    <Alert
      type="warning"
      showIcon
      title={t('draw.results.pending_alert', { count })}
      action={
        filterActive ? undefined : (
          <Button size="small" onClick={onShow}>
            {t('draw.results.pending_alert_show')}
          </Button>
        )
      }
    />
  )
}

export default PendingChangeRequestsAlert
