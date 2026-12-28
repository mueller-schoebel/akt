/**
 * PlatformStatsPanel Component
 * Platform-wide aggregate stats for the Super Admin dashboard (HAP-30):
 * total customer accounts, cross-org customer rate, and active web push
 * subscribers. Single headline numbers, not a chart — see the dataviz
 * guidance's "sometimes the answer is not a chart" note.
 */

import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, Card, Col, Row, Statistic } from 'antd'
import { TeamOutlined, GlobalOutlined, BellOutlined } from '@ant-design/icons'
import { organizationService } from '@shared/services/organization/organizationService'
import { translateApiError } from '@shared/utils'
import type { PlatformStats } from '@shared/types'
import * as styles from './PlatformStatsPanel.styles'

/**
 * PlatformStatsPanel - fetches and renders the Super Admin's platform-wide stat tiles.
 * @returns The platform stats panel.
 */
export function PlatformStatsPanel() {
  const { t } = useTranslation('shared')
  const [stats, setStats] = useState<PlatformStats | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(function () {
    /**
     * Fetches the platform-wide stats and stores them (or the translated error).
     */
    async function loadStats() {
      try {
        const data = await organizationService.getPlatformStats()
        setStats(data)
      } catch (err: unknown) {
        setError(translateApiError(err, t('platform_stats.load_error')))
      }
    }
    loadStats()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (error) {
    return <Alert title={error} type="error" showIcon style={styles.alert} />
  }

  if (!stats) {
    return null
  }

  return (
    <Row gutter={16} style={styles.row}>
      <Col xs={24} sm={8}>
        <Card>
          <Statistic
            title={t('platform_stats.total_customer_accounts')}
            value={stats.total_customer_accounts}
            prefix={<TeamOutlined />}
          />
        </Card>
      </Col>
      <Col xs={24} sm={8}>
        <Card>
          <Statistic
            title={t('platform_stats.cross_org_customer_rate')}
            value={stats.cross_org_customer_rate * 100}
            precision={1}
            suffix="%"
            prefix={<GlobalOutlined />}
          />
        </Card>
      </Col>
      <Col xs={24} sm={8}>
        <Card>
          <Statistic
            title={t('platform_stats.active_web_push_subscribers')}
            value={stats.active_web_push_subscribers}
            prefix={<BellOutlined />}
          />
        </Card>
      </Col>
    </Row>
  )
}

export default PlatformStatsPanel
