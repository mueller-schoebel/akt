/**
 * DashboardScreen Component
 * Org-admin analytics dashboard: year KPIs (#1097), deliveries per door day (#1098), plus
 * registration, fulfillment, and delivery-method breakdowns (HAP-29).
 */

import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, Row, Col, Spin, Typography } from 'antd'
import { useYear } from '@shared/context'
import { dashboardService } from '@shared/services/dashboard'
import { translateApiError } from '@shared/utils'
import type { DashboardStats } from '@shared/types'
import {
  RegistrationBreakdownChart,
  FulfillmentBreakdownChart,
  DeliveryMethodBreakdownChart,
  PendingRequestsCard,
  ProgressKpiRow,
  DeliveryByDayChart,
} from './components'
import * as styles from './DashboardScreen.styles'

const { Title } = Typography

/**
 * DashboardScreen - fetches and renders the org-admin dashboard's breakdown charts.
 * @returns The dashboard screen.
 */
export function DashboardScreen() {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()

  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadStats = useCallback(
    async function () {
      setLoading(true)
      setError(null)
      try {
        const data = await dashboardService.getStats(currentYear)
        setStats(data)
      } catch (err: unknown) {
        // `t` is deliberately excluded from the dependency array below: its
        // identity is unstable across renders (see AT-199), and including
        // it here would re-trigger the effect that calls loadStats() on
        // every render, causing a continuous refetch loop.
        setError(translateApiError(err, t('dashboard.load_error')))
      } finally {
        setLoading(false)
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [currentYear]
  )

  useEffect(
    function () {
      loadStats()
    },
    [loadStats]
  )

  if (loading) {
    return (
      <div style={styles.loadingContainer}>
        <Spin size="large" />
      </div>
    )
  }

  if (error) {
    return <Alert title={error} type="error" showIcon />
  }

  if (!stats) {
    return null
  }

  return (
    <div>
      <Title level={4}>
        {t('dashboard.title')} {currentYear}
      </Title>
      <Row gutter={[16, 16]}>
        <Col xs={24}>
          <ProgressKpiRow year={currentYear} />
        </Col>
        <Col xs={24}>
          <PendingRequestsCard
            pendingChangeRequests={stats.pending_change_requests ?? 0}
            pendingContactChanges={stats.pending_contact_changes ?? 0}
          />
        </Col>
        <Col xs={24}>
          <DeliveryByDayChart year={currentYear} />
        </Col>
        <Col xs={24} lg={12}>
          <RegistrationBreakdownChart data={stats.registration_breakdown} />
        </Col>
        <Col xs={24} lg={12}>
          <FulfillmentBreakdownChart data={stats.fulfillment_breakdown} />
        </Col>
        <Col xs={24}>
          <DeliveryMethodBreakdownChart data={stats.delivery_method_breakdown} />
        </Col>
      </Row>
    </div>
  )
}

export default DashboardScreen
