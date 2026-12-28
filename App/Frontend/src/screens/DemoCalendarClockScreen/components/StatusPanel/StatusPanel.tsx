/**
 * StatusPanel Component
 * Shows the active simulated date next to the real date, with a demo-only hint and reset action.
 */

import { useTranslation } from 'react-i18next'
import { Button, Tag, Typography } from 'antd'
import { InfoCircleOutlined, UndoOutlined } from '@ant-design/icons'
import * as styles from './StatusPanel.styles'

const { Text, Title } = Typography

/** Props for {@link StatusPanel}. */
export interface StatusPanelProps {
  /** The simulated date, or null when the real date is used. */
  simulatedDate: Date | null
  /** The real current date. */
  realDate: Date
  /** Disables the reset button (e.g. while saving). */
  disabled?: boolean
  /** Called when the user wants to return to the real date. */
  onReset: () => void
}

/**
 * Renders both dates, a status tag, the demo-only hint and the reset button.
 * @param props - Component props.
 * @param props.simulatedDate - Simulated date or null.
 * @param props.realDate - Real current date.
 * @param props.disabled - Disables the reset button.
 * @param props.onReset - Reset handler.
 * @returns The status panel.
 */
export function StatusPanel({ simulatedDate, realDate, disabled, onReset }: StatusPanelProps) {
  const { t, i18n } = useTranslation('shared')
  /**
   * Formats a date for the active UI language.
   * @param date - The date to format.
   * @returns The long localized date string.
   */
  const format = (date: Date) =>
    new Intl.DateTimeFormat(i18n.language, {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }).format(date)
  const active = simulatedDate !== null

  return (
    <div style={styles.panel} aria-live="polite">
      <div style={styles.row}>
        <Text type="secondary">{t('demoCalendarClock.status.simulated')}</Text>
        <Title level={4} style={styles.value}>
          {active ? format(simulatedDate) : t('demoCalendarClock.usingRealDate')}
        </Title>
        <div>
          <Tag style={active ? styles.activeTag : undefined}>
            {t(
              active ? 'demoCalendarClock.status.tagActive' : 'demoCalendarClock.status.tagInactive'
            )}
          </Tag>
        </div>
      </div>
      <div style={styles.row}>
        <Text type="secondary">{t('demoCalendarClock.status.real')}</Text>
        <Text strong>{format(realDate)}</Text>
      </div>
      <Button
        block
        icon={<UndoOutlined aria-hidden />}
        disabled={disabled || !active}
        onClick={onReset}
      >
        {t('demoCalendarClock.resetButton')}
      </Button>
      <Text style={styles.hint}>
        <InfoCircleOutlined aria-hidden /> {t('demoCalendarClock.status.demoOnlyHint')}
      </Text>
    </div>
  )
}

export default StatusPanel
