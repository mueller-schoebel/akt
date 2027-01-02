/* eslint-disable jsdoc/require-jsdoc */
import { Alert, Row, Col, Statistic, Divider } from 'antd'
import { NumberOutlined, TeamOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { YearMetadata } from '@shared/types'
import * as styles from '../YearMetadataManager.styles'

export interface YearMetadataStatsProps {
  metadata: YearMetadata
  t: TFunction
}

/**
 * YearMetadataStats - Statistics row displaying configured metadata.
 * @param props - Component props.
 * @returns React element.
 */
export function YearMetadataStats(props: YearMetadataStatsProps) {
  const { metadata, t } = props
  const numbersAbove = metadata.numbers_above_highest ?? []
  return (
    <>
      {numbersAbove.length > 0 && (
        <Alert
          type="warning"
          showIcon
          style={styles.formRow}
          title={t('year_metadata.above_highest_title')}
          description={t('year_metadata.above_highest_desc', { numbers: numbersAbove.join(', ') })}
        />
      )}
      <Row gutter={16} style={styles.formRow}>
        <Col xs={24} sm={8}>
          <Statistic
            title={t('year_metadata.highest_ticket_number_label')}
            value={metadata.highest_ticket_number}
            prefix={<NumberOutlined />}
          />
        </Col>
        <Col xs={24} sm={8}>
          <Statistic
            title={t('year_metadata.max_double_winners_label')}
            value={metadata.max_double_winners}
            prefix={<TeamOutlined />}
          />
        </Col>
        <Col xs={24} sm={8}>
          <Statistic
            title={t('year_metadata.max_triple_winners_label')}
            value={metadata.max_triple_winners}
            prefix={<TeamOutlined />}
          />
        </Col>
      </Row>
      <Divider />
    </>
  )
}
