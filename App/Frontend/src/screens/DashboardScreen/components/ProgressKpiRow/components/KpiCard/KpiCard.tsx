/**
 * KpiCard Component
 * One card of the dashboard's KPI row: a statistic plus a secondary line.
 */

import type { ReactNode } from 'react'
import { Card, Col, Statistic } from 'antd'
import * as styles from './KpiCard.styles'

/** Props for {@link KpiCard}. */
interface KpiCardProps {
  title: string
  value: string | number
  suffix?: string
  /** Secondary line below the statistic (hint, progress bar, detail). */
  footer: ReactNode
}

/**
 * Renders one KPI as a card in a responsive column.
 * @param props - Component props.
 * @param props.title - The KPI's label.
 * @param props.value - The KPI's value.
 * @param props.suffix - Optional text after the value.
 * @param props.footer - Secondary line below the value.
 * @returns The card in its column.
 */
export function KpiCard({ title, value, suffix, footer }: KpiCardProps) {
  return (
    <Col flex="1 1 200px">
      <Card style={styles.card}>
        <Statistic title={title} value={value} suffix={suffix} />
        {footer}
      </Card>
    </Col>
  )
}
