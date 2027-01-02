/* eslint-disable jsdoc/require-jsdoc */
/**
 * DrawResults Component
 * Orchestrates display of draw results with statistics and assignments.
 */

import { useEffect, useState } from 'react'
import { Space, App } from 'antd'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { DELIVERY_METHOD_SHIPPING, DELIVERY_METHOD_PICKUP, LONG_ERROR_SECONDS } from '@shared/constants/app'
import { drawService } from '@shared/services/draw'
import { trackDrawExecution } from './utils/trackDrawExecution'
import { isApiError, translateApiError, eventBus, EVENTS } from '@shared/utils'
import { useYearMetadataStatus, useAuth, usePermission } from '@shared/hooks'
import { styles } from './DrawResults.styles'
import type { DrawAssignment } from '@shared/types/draw'
import EntityList from '@components/EntityList/EntityList'
import { DrawResultsHeader } from './DrawResultsHeader'
import { DrawResultsEmpty } from './DrawResultsEmpty'
import { DrawResultsFilters } from './DrawResultsFilters'
import { DrawResultsStatistics } from './DrawResultsStatistics'
import { getDrawAssignmentColumns } from './columns/getDrawAssignmentColumns'
import { getDeliveryMethods } from './utils/getDeliveryMethods'
import { DrawConfirmModals } from './DrawConfirmModals'
import { getDrawAssignmentService } from './utils/getDrawAssignmentService'
import { useDrawAssignmentsFilter } from './hooks/useDrawAssignmentsFilter'
import { usePendingChangeHandlers } from './hooks/usePendingChangeHandlers'
import { applyAssignmentUpdate } from './utils/applyAssignmentUpdate'
import { PendingChangeActions } from './PendingChangeActions'
import { PendingChangeRequestsAlert } from './PendingChangeRequestsAlert'
import { getPendingChangeColumn } from './columns/getPendingChangeColumn'
import { useLatestDraw } from './hooks/useLatestDraw'
import { createDrawAssignmentMobileCardRenderer } from './components'
interface DrawResultsProps {
  year: number
}

export function DrawResults({ year }: DrawResultsProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const { user } = useAuth()
  const canWrite = usePermission('draws', 'write') // AT-353: read-only hides all edit controls
  const { latestDraw, setLatestDraw, loading } = useLatestDraw(year)
  const { metadataExists, isLoading: metadataLoading } = useYearMetadataStatus(year)
  const [showForceConfirm, setShowForceConfirm] = useState(false)
  const [showStartConfirm, setShowStartConfirm] = useState(false)
  const [deliveryMethods, setDeliveryMethods] = useState<string[]>([
    DELIVERY_METHOD_SHIPPING,
    DELIVERY_METHOD_PICKUP,
  ])

  const filters = useDrawAssignmentsFilter(latestDraw?.results.assignments)
  const { filterStatus, filterDelivery, filterPending, pendingCount, filteredAssignments } = filters

  useEffect(() => {
    if (latestDraw) setDeliveryMethods(getDeliveryMethods(latestDraw.results.assignments))
  }, [latestDraw])

  const requestExecuteDraw = () => setShowStartConfirm(true)

  const handleExecuteDraw = async (force: boolean = false) => {
    setShowForceConfirm(false)
    setShowStartConfirm(false)
    try {
      setLatestDraw(await trackDrawExecution(force, drawService.executeDraw(year, { force })))
      message.success(t('draw.results.success_draw'))
      eventBus.emit(EVENTS.DRAW_UPDATED)
    } catch (error: unknown) {
      if (isApiError(error) && error.errorCode === 'draw.already_exists') {
        setShowForceConfirm(true)
      } else {
        message.error(translateApiError(error, t('draw.results.load_error')), LONG_ERROR_SECONDS)
      }
    }
  }

  const [lockedExecuteDraw, executing] = useSubmitLock(handleExecuteDraw)

  const handleUpdateAssignment = async (
    record: DrawAssignment, field: keyof DrawAssignment, value: string
  ) => {
    try {
      const updated = await drawService.updateAssignment(record.id, { [field]: value })
      if (field === 'delivery_method' && !deliveryMethods.includes(value)) {
        setDeliveryMethods((prev) => [...prev, value].sort())
        message.success(t('draw.results.shipping_added', { value }))
      }
      setLatestDraw(applyAssignmentUpdate(latestDraw, updated))
    } catch {
      message.error(t('draw.results.save_error'))
    }
  }

  const { handleAcceptChange, handleRejectChange } = usePendingChangeHandlers(
    latestDraw, setLatestDraw, t
  )

  const updateHandler = canWrite ? handleUpdateAssignment : undefined
  const columns = [
    ...getDrawAssignmentColumns(updateHandler, deliveryMethods, user?.currency ?? 'EUR', t),
    getPendingChangeColumn(t),
  ]

  const assignmentService = getDrawAssignmentService(
    filteredAssignments,
    t('draw.results.delete_error', { id: '' })
  )

  const confirmModal = (
    <DrawConfirmModals
      year={year}
      executing={executing}
      showForceConfirm={showForceConfirm}
      showStartConfirm={showStartConfirm}
      onConfirmForce={() => lockedExecuteDraw(true)}
      onCancelForce={() => setShowForceConfirm(false)}
      onConfirmStart={() => lockedExecuteDraw(false)}
      onCancelStart={() => setShowStartConfirm(false)}
      t={t}
    />
  )

  const metadataMissing = metadataLoading || !metadataExists

  if (!latestDraw && !loading) {
    return (
      <>
        <DrawResultsEmpty
          year={year}
          executing={executing}
          onExecuteDraw={requestExecuteDraw}
          metadataMissing={metadataMissing}
          canExecute={canWrite}
        />
        {confirmModal}
      </>
    )
  }

  return (
    <Space orientation="vertical" size="large" style={styles.table}>
      <DrawResultsHeader
        year={year}
        latestDraw={latestDraw}
        executing={executing}
        onExecuteDraw={requestExecuteDraw}
        metadataMissing={metadataMissing}
        canExecute={canWrite}
      />
      {latestDraw && <DrawResultsStatistics latestDraw={latestDraw} />}
      <PendingChangeRequestsAlert
        count={pendingCount}
        filterActive={filterPending === 'offen'}
        onShow={() => filters.setFilterPending('offen')}
        t={t}
      />
      {latestDraw && (
        <EntityList<DrawAssignment>
          title={t('draw.results.title')}
          entityNameSingular={t('draw.results.entity_name_singular')}
          entityNamePlural={t('draw.results.entity_name_plural')}
          service={assignmentService}
          refreshKey={filteredAssignments}
          entitiesKey="assignments"
          columns={columns}
          searchPlaceholder={t('draw.results.search_placeholder')}
          defaultPageSize={50}
          editMode="inline"
          hideCreateButton
          hideDeleteAction
          hideEditAction
          renderMobileCard={createDrawAssignmentMobileCardRenderer({
            t, currency: user?.currency ?? 'EUR', deliveryMethods, handleUpdateAssignment: updateHandler,
          })}
          additionalActions={(record) => canWrite && (
            <PendingChangeActions record={record} onAccept={handleAcceptChange} onReject={handleRejectChange} />
          )}
          customFilters={
            <DrawResultsFilters
              filterStatus={filterStatus}
              filterDelivery={filterDelivery}
              filterPending={filterPending}
              pendingCount={pendingCount}
              deliveryMethods={deliveryMethods}
              filteredCount={filteredAssignments.length}
              totalCount={latestDraw?.results.assignments.length || 0}
              onStatusChange={filters.setFilterStatus}
              onDeliveryChange={filters.setFilterDelivery}
              onPendingChange={filters.setFilterPending}
            />
          }
        />
      )}
      {confirmModal}
    </Space>
  )
}
