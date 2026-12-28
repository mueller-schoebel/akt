/**
 * OrganizationStatesRow Component
 * Organization counts per state for the Super-Admin panel (#1099, spec P1):
 * created, active, soft-deleted, and demo. Demo organizations are shown on
 * their own and are not part of the other three figures (decision F1).
 */

import { useTranslation } from 'react-i18next'
import { Card, Col, Row, Statistic } from 'antd'
import {
  BankOutlined,
  CheckCircleOutlined,
  DeleteOutlined,
  ExperimentOutlined,
} from '@ant-design/icons'
import type { ReactNode } from 'react'
import type { OrganizationStates } from '@shared/types'
import * as styles from './OrganizationStatesRow.styles'

/** Props for {@link OrganizationStatesRow}. */
interface OrganizationStatesRowProps {
  states: OrganizationStates
}

/**
 * Renders one stat tile per organization state.
 * @param props - Component props.
 * @param props.states - The organization counts per state.
 * @returns The stat tile row.
 */
export function OrganizationStatesRow({ states }: OrganizationStatesRowProps) {
  const { t } = useTranslation('shared')

  const tiles: { key: string; title: string; value: number; icon: ReactNode }[] = [
    {
      key: 'created',
      title: t('usage_stats.org_states.created'),
      value: states.created,
      icon: <BankOutlined />,
    },
    {
      key: 'active',
      title: t('usage_stats.active_organizations'),
      value: states.active,
      icon: <CheckCircleOutlined />,
    },
    {
      key: 'soft_deleted',
      title: t('usage_stats.org_states.soft_deleted'),
      value: states.soft_deleted,
      icon: <DeleteOutlined />,
    },
    {
      key: 'demo',
      title: t('usage_stats.org_states.demo'),
      value: states.demo,
      icon: <ExperimentOutlined />,
    },
  ]

  return (
    <Row gutter={[16, 16]} style={styles.row}>
      {tiles.map((tile) => (
        <Col key={tile.key} xs={24} sm={12} md={6}>
          <Card>
            <Statistic title={tile.title} value={tile.value} prefix={tile.icon} />
          </Card>
        </Col>
      ))}
    </Row>
  )
}
