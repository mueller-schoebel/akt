/**
 * UsageStatsPanel Component
 * Platform-wide usage figures for the Super Admin dashboard (AT-154, #1099):
 * organization counts per state, feature-usage tiles (draws started, items/
 * donors/customers created, logins), and a draws-per-month chart. All of it
 * is self-hosted, aggregate-only product analytics with no personal data;
 * demo organizations are counted on their own and left out of every other
 * figure (decision F1).
 */

import { useTranslation } from 'react-i18next'
import { Alert, Card, Col, Row, Statistic, Typography } from 'antd'
import {
  TrophyOutlined,
  TagsOutlined,
  GiftOutlined,
  TeamOutlined,
  LoginOutlined,
} from '@ant-design/icons'
import type { ReactNode } from 'react'
import { translateApiError } from '@shared/utils'
import { DrawsPerMonthChart, OrganizationStatesRow } from './components'
import { useUsageStats } from './hooks'
import * as styles from './UsageStatsPanel.styles'

const { Text } = Typography

/** Usage tiles: literal i18n key (so lint:i18n sees it), event type, and icon. */
const EVENT_TILES: { titleKey: string; eventType: string; icon: ReactNode }[] = [
  { titleKey: 'usage_stats.draws_started', eventType: 'draw.started', icon: <TrophyOutlined /> },
  { titleKey: 'usage_stats.items_created', eventType: 'item.created', icon: <TagsOutlined /> },
  { titleKey: 'usage_stats.donators_created', eventType: 'donator.created', icon: <GiftOutlined /> },
  { titleKey: 'usage_stats.customers_created', eventType: 'customer.created', icon: <TeamOutlined /> },
  { titleKey: 'usage_stats.logins', eventType: 'auth.login', icon: <LoginOutlined /> },
]

/**
 * UsageStatsPanel - fetches and renders the Super Admin's usage figures.
 * @returns The usage stats panel, a loading card, or an error alert.
 */
export function UsageStatsPanel() {
  const { t } = useTranslation('shared')
  const { data, loading, error } = useUsageStats()

  if (error) {
    const text = translateApiError(error, t('usage_stats.load_error'))
    return <Alert title={text} type="error" showIcon style={styles.alert} />
  }

  if (loading || !data) {
    return <Card loading style={styles.section} />
  }

  return (
    <section style={styles.section}>
      <OrganizationStatesRow states={data.organization_states} />
      <Row gutter={[16, 16]} style={styles.row}>
        {EVENT_TILES.map((tile) => (
          <Col key={tile.titleKey} xs={24} sm={12} md={8} xl={4}>
            <Card>
              <Statistic
                title={t(tile.titleKey)}
                value={data.events_by_type[tile.eventType] ?? 0}
                prefix={tile.icon}
              />
            </Card>
          </Col>
        ))}
      </Row>
      <DrawsPerMonthChart months={data.draws_per_month} />
      <Text type="secondary" style={styles.note}>
        {t('usage_stats.demo_excluded_note')}
      </Text>
    </section>
  )
}

export default UsageStatsPanel
