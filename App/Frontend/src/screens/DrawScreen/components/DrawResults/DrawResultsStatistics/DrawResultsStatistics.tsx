/**
 * DrawResultsStatistics Component
 * Displays statistics about the draw (total items, assignments, winners, days)
 */

import { Row, Col, Card, Statistic } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { HelpTooltip } from '@components/HelpTooltip'
import { styles } from './DrawResultsStatistics.styles'
import type { DrawResult } from '@shared/types/draw'

interface DrawResultsStatisticsProps {
  latestDraw: DrawResult
}

/**
 * DrawResultsStatistics - Displays key statistics from a draw result
 *
 * Shows statistics cards for total items, assigned items, unique winners, and days with draws.
 * @param props - Component props
 * @param props.latestDraw - The latest DrawResult object containing statistics data
 * @returns Grid of statistics cards with draw metrics
 */
export function DrawResultsStatistics({ latestDraw }: DrawResultsStatisticsProps) {
  const { t } = useTranslation('shared')
  const { results } = latestDraw

  return (
    <Row gutter={16}>
      <Col xs={12} sm={6}>
        <Card>
          <Statistic
            title={
              <>
                {t('draw.results.stat_total_items')}{' '}
                <HelpTooltip helpKey="help.draw.statTotalItems" />
              </>
            }
            value={results.total_items}
            prefix={<CalendarOutlined />}
          />
        </Card>
      </Col>
      <Col xs={12} sm={6}>
        <Card>
          <Statistic
            title={
              <>
                {t('draw.results.stat_assigned_items')}{' '}
                <HelpTooltip helpKey="help.draw.statAssignedItems" />
              </>
            }
            value={results.total_assignments}
            styles={{ content: styles.statisticValue }}
          />
        </Card>
      </Col>
      <Col xs={12} sm={6}>
        <Card>
          <Statistic
            title={
              <>
                {t('draw.results.stat_winners')} <HelpTooltip helpKey="help.draw.statWinners" />
              </>
            }
            value={results.statistics.unique_winners}
          />
        </Card>
      </Col>
      <Col xs={12} sm={6}>
        <Card>
          <Statistic
            title={
              <>
                {t('draw.results.stat_days_with_prizes')}{' '}
                <HelpTooltip helpKey="help.draw.statDaysWithPrizes" />
              </>
            }
            value={results.statistics.days_with_draws}
          />
        </Card>
      </Col>
    </Row>
  )
}
