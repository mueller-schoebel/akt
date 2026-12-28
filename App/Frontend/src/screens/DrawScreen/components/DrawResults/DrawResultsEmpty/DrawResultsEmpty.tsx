/**
 * DrawResultsEmpty Component
 * Displays empty state when no draw has been executed
 */

import { Card, Space, Button, Tooltip, Typography } from 'antd'
import { PlayCircleOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from './DrawResultsEmpty.styles'

const { Text } = Typography

interface DrawResultsEmptyProps {
  year: number
  executing: boolean
  onExecuteDraw: () => void
  /** AT-136: disables the execute button until year metadata has been entered. */
  metadataMissing?: boolean
  /** AT-353: false hides the execute button (read-only draws permission). Defaults to true. */
  canExecute?: boolean
}

/**
 * DrawResultsEmpty - Displays empty state message when no draw has been executed
 *
 * Shows a placeholder message with call-to-action button to execute the first draw.
 * @param props - Component props
 * @param props.year - The tombola year for display context
 * @param props.executing - Whether the draw execution is in progress
 * @param props.onExecuteDraw - Callback function when execute draw button is clicked
 * @param props.metadataMissing - AT-136: disables the button + shows a hint until year metadata exists
 * @param props.canExecute - AT-353: false hides the execute button for read-only users
 * @returns Card component displaying empty state with action button
 */
export function DrawResultsEmpty({
  year,
  executing,
  onExecuteDraw,
  metadataMissing,
  canExecute = true,
}: DrawResultsEmptyProps) {
  const { t } = useTranslation('shared')

  const button = (
    <Button
      type="primary"
      size="large"
      icon={<PlayCircleOutlined />}
      onClick={onExecuteDraw}
      loading={executing}
      disabled={metadataMissing}
    >
      {t('draw.results.empty_btn')}
    </Button>
  )

  return (
    <Card>
      <Space orientation="vertical" size="large" style={styles.container}>
        <PlayCircleOutlined style={styles.icon} />
        <h2>{t('draw.results.empty_title', { year })}</h2>
        <p>{t('draw.results.empty_desc')}</p>
        {canExecute &&
          (metadataMissing ? (
            <>
              <Tooltip title={t('draw.results.metadata_required_hint')}>{button}</Tooltip>
              <Text style={styles.metadataHint}>{t('draw.results.metadata_required_hint')}</Text>
            </>
          ) : (
            button
          ))}
      </Space>
    </Card>
  )
}
