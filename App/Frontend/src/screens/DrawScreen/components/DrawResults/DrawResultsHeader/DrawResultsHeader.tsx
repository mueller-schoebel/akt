/**
 * DrawResultsHeader Component
 * Displays title, draw date, and action buttons
 */

import { Card, Row, Col, Space, Button, Tooltip, Typography } from 'antd'
import { PlayCircleOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import ExportButton from '@/components/ExportButton/ExportButton'
import { styles } from './DrawResultsHeader.styles'
import type { DrawResult } from '@shared/types/draw'

const { Text } = Typography

interface DrawResultsHeaderProps {
  year: number
  latestDraw: DrawResult | null
  executing: boolean
  onExecuteDraw: () => void
  /** AT-136: disables the (re-)execute button until year metadata has been entered. */
  metadataMissing?: boolean
  /** AT-353: false hides the execute button (read-only draws permission). Defaults to true. */
  canExecute?: boolean
}

/**
 * DrawResultsHeader - Displays draw title, date, and action buttons
 *
 * Shows the year, draw execution date, export button, and execute draw button.
 * @param props - Component props
 * @param props.year - The tombola year for display
 * @param props.latestDraw - The latest DrawResult or null if not executed
 * @param props.executing - Whether draw execution is in progress
 * @param props.onExecuteDraw - Callback when execute/re-execute draw button is clicked
 * @param props.metadataMissing - AT-136: disables the button + shows a hint until year metadata exists
 * @param props.canExecute - AT-353: false hides the execute button for read-only users
 * @returns Card component containing header with draw title and action buttons
 */
export function DrawResultsHeader({
  year,
  latestDraw,
  executing,
  onExecuteDraw,
  metadataMissing,
  canExecute = true,
}: DrawResultsHeaderProps) {
  const { t, i18n } = useTranslation('shared')

  const formattedDate = latestDraw
    ? new Date(latestDraw.draw_at).toLocaleString(i18n.language.startsWith('de') ? 'de-DE' : 'en-US')
    : ''

  const singleDayDonators = (latestDraw?.single_day_donators ?? []).map((d) => d.name).join(', ')

  const executeButton = (
    <Button
      type="primary"
      size="large"
      icon={<PlayCircleOutlined />}
      onClick={onExecuteDraw}
      loading={executing}
      disabled={metadataMissing}
    >
      {latestDraw ? t('draw.results.header_reexecute') : t('draw.results.header_execute')}
    </Button>
  )

  return (
    <Card>
      <Row gutter={[16, 16]} align="middle">
        <Col xs={24} sm="auto">
          <Space orientation="vertical" size="small">
            <h2 style={styles.title}>{t('draw.results.header_title', { year })}</h2>
            {latestDraw && (
              <span style={styles.subtitle}>
                {t('draw.results.header_subtitle', { date: formattedDate })}
              </span>
            )}
            {singleDayDonators && (
              <Text type="secondary">
                {t('draw.results.header_single_day', { donators: singleDayDonators })}
              </Text>
            )}
          </Space>
        </Col>
        <Col xs={24} sm="auto">
          <Space wrap>
            <ExportButton year={year} />
            {canExecute &&
              (metadataMissing ? (
                <Tooltip title={t('draw.results.metadata_required_hint')}>{executeButton}</Tooltip>
              ) : (
                executeButton
              ))}
          </Space>
        </Col>
      </Row>
      {canExecute && metadataMissing && (
        <Row justify="end">
          <Text style={styles.metadataHint}>{t('draw.results.metadata_required_hint')}</Text>
        </Row>
      )}
    </Card>
  )
}
