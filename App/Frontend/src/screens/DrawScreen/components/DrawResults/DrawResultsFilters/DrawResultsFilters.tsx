/**
 * DrawResultsFilters Component
 * Displays filter controls for status, delivery method, and open change requests
 */

import { useId } from 'react'
import { Row, Col, Space, Select } from 'antd'
import { useTranslation } from 'react-i18next'
import { DELIVERY_METHOD_SHIPPING, DELIVERY_METHOD_PICKUP } from '@shared/constants/app'
import type { PendingFilter } from '../hooks/useDrawAssignmentsFilter'
import { HelpTooltip } from '@components/HelpTooltip'
import { styles } from './DrawResultsFilters.styles'

interface DrawResultsFiltersProps {
  filterStatus: string
  filterDelivery: string
  filterPending: PendingFilter
  pendingCount: number
  deliveryMethods: string[]
  filteredCount: number
  totalCount: number
  onStatusChange: (value: string) => void
  onDeliveryChange: (value: string) => void
  onPendingChange: (value: PendingFilter) => void
}

/**
 * DrawResultsFilters - Displays filter controls for draw assignment results
 *
 * Provides dropdown filters for status, delivery method, and open change requests (HAP-44)
 * with result count display.
 * @param props - Component props
 * @param props.filterStatus - Currently selected status filter value
 * @param props.filterDelivery - Currently selected delivery method filter value
 * @param props.filterPending - Currently selected change-request filter value
 * @param props.pendingCount - Number of assignments with an open change request
 * @param props.deliveryMethods - Array of available delivery methods for dropdown
 * @param props.filteredCount - Number of results matching current filters
 * @param props.totalCount - Total number of assignments available
 * @param props.onStatusChange - Callback when status filter changes
 * @param props.onDeliveryChange - Callback when delivery method filter changes
 * @param props.onPendingChange - Callback when the change-request filter changes
 * @returns Row component with the filter controls
 */
export function DrawResultsFilters({
  filterStatus,
  filterDelivery,
  filterPending,
  pendingCount,
  deliveryMethods,
  filteredCount,
  totalCount,
  onStatusChange,
  onDeliveryChange,
  onPendingChange,
}: DrawResultsFiltersProps) {
  const { t } = useTranslation('shared')
  // Each <label> points at its Select's input so screen readers announce the filter name (AT-350).
  const idPrefix = useId()
  const statusId = `${idPrefix}-status`
  const deliveryId = `${idPrefix}-delivery`
  const pendingId = `${idPrefix}-pending`

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} sm={12} lg={6}>
        <Space orientation="vertical" style={styles.filterSpace} size="small">
          <label htmlFor={statusId} style={styles.filterLabel}>
            {t('draw.results.filter_status')}: <HelpTooltip helpKey="help.draw.status" />
          </label>
          <Select
            id={statusId}
            value={filterStatus}
            onChange={onStatusChange}
            style={styles.filterSelect}
          >
            <Select.Option value="alle">{t('draw.results.status_all')}</Select.Option>
            <Select.Option value="offen">{t('draw.results.status_open')}</Select.Option>
            <Select.Option value="verteilt">{t('draw.results.status_distributed')}</Select.Option>
            <Select.Option value="problem">{t('draw.results.status_problem')}</Select.Option>
          </Select>
        </Space>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Space orientation="vertical" style={styles.filterSpace} size="small">
          <label htmlFor={deliveryId} style={styles.filterLabel}>
            {t('draw.results.filter_delivery')}:
          </label>
          <Select
            id={deliveryId}
            value={filterDelivery}
            onChange={onDeliveryChange}
            style={styles.filterSelect}
          >
            <Select.Option value="alle">{t('draw.results.status_all')}</Select.Option>
            {deliveryMethods.map((method) => {
              const label =
                method === DELIVERY_METHOD_SHIPPING
                  ? t('draw.delivery_methods.shipping')
                  : method === DELIVERY_METHOD_PICKUP
                    ? t('draw.delivery_methods.pickup')
                    : method
              return (
                <Select.Option key={method} value={method}>
                  {label}
                </Select.Option>
              )
            })}
          </Select>
        </Space>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Space orientation="vertical" style={styles.filterSpace} size="small">
          <label htmlFor={pendingId} style={styles.filterLabel}>
            {t('draw.results.filter_pending')}: <HelpTooltip helpKey="help.draw.pendingFilter" />
          </label>
          <Select
            id={pendingId}
            value={filterPending}
            onChange={onPendingChange}
            style={styles.filterSelect}
          >
            <Select.Option value="alle">{t('draw.results.status_all')}</Select.Option>
            <Select.Option value="offen">
              {t('draw.results.pending_only', { count: pendingCount })}
            </Select.Option>
          </Select>
        </Space>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Space orientation="vertical" style={styles.filterSpace} size="small">
          <label style={styles.filterLabel}>&nbsp;</label>
          <div style={styles.resultCountContainer}>
            {t('draw.results.filter_count', { filtered: filteredCount, total: totalCount })}
          </div>
        </Space>
      </Col>
    </Row>
  )
}
