/**
 * DemoCalendarClockScreen Component
 * Lets a demo-org admin move the simulated Advent date live during a presentation (HAP-26).
 */

import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, Card, Col, Row, Spin, Typography } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import { useYear } from '@shared/context'
import { calendarClockService } from '@shared/services/calendarClock'
import { translateApiError } from '@shared/utils'
import { DayGrid, StatusPanel } from './components'
import * as styles from './DemoCalendarClockScreen.styles'

const { Text } = Typography

const LAST_GRID_DAY = 24
const DECEMBER = 11

/**
 * Extracts the day-of-month from an ISO `YYYY-MM-DD` string.
 * @param isoDate - The stored simulated_date, or null.
 * @returns The day-of-month, or null if there is no override.
 */
function dayFromIsoDate(isoDate: string | null): number | null {
  if (!isoDate) return null
  const day = Number(isoDate.slice(-2))
  return Number.isNaN(day) ? null : day
}

/**
 * DemoCalendarClockScreen - reads and updates the demo org's calendar-clock override.
 * @returns The demo calendar clock screen.
 */
export function DemoCalendarClockScreen() {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()

  const [realDate] = useState(() => new Date())
  const [day, setDay] = useState<number | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadStatus = useCallback(async function () {
    setLoading(true)
    setError(null)
    try {
      const simulatedDate = await calendarClockService.getSimulatedDate()
      setDay(dayFromIsoDate(simulatedDate))
    } catch (err: unknown) {
      setError(translateApiError(err, t('demoCalendarClock.loadError')))
    } finally {
      setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(
    function () {
      loadStatus()
    },
    [loadStatus]
  )

  /**
   * Persists a new simulated day, formatted as `YYYY-12-DD` for the current year.
   * @param newDay - The day-of-month to set (1-24).
   */
  const saveDay = async (newDay: number) => {
    setError(null)
    try {
      const isoDate = `${currentYear}-12-${String(newDay).padStart(2, '0')}`
      const saved = await calendarClockService.setSimulatedDate(isoDate)
      setDay(dayFromIsoDate(saved))
    } catch (err: unknown) {
      setError(translateApiError(err, t('demoCalendarClock.saveError')))
    }
  }

  /**
   * Clears the simulated-date override, reverting to the real calendar date.
   */
  const handleReset = async () => {
    setError(null)
    try {
      const saved = await calendarClockService.setSimulatedDate(null)
      setDay(dayFromIsoDate(saved))
    } catch (err: unknown) {
      setError(translateApiError(err, t('demoCalendarClock.saveError')))
    }
  }

  const isRealDayInGrid =
    realDate.getFullYear() === currentYear &&
    realDate.getMonth() === DECEMBER &&
    realDate.getDate() <= LAST_GRID_DAY
  const realDay = isRealDayInGrid ? realDate.getDate() : null
  const simulatedDate = day === null ? null : new Date(currentYear, DECEMBER, day)

  return (
    <Card
      title={
        <span>
          <CalendarOutlined aria-hidden /> {t('demoCalendarClock.title')}
        </span>
      }
    >
      <Text type="secondary" style={styles.description}>
        {t('demoCalendarClock.description')}
      </Text>

      {error && <Alert title={error} type="error" showIcon style={styles.alert} />}

      <Spin spinning={loading}>
        <Row gutter={[24, 24]}>
          <Col xs={24} lg={10}>
            <StatusPanel
              simulatedDate={simulatedDate}
              realDate={realDate}
              disabled={loading}
              onReset={handleReset}
            />
          </Col>
          <Col xs={24} lg={14}>
            <Text strong style={styles.gridLabel}>
              {t('demoCalendarClock.grid.label')}
            </Text>
            <DayGrid selectedDay={day} realDay={realDay} disabled={loading} onSelect={saveDay} />
            {realDay !== null && (
              <Text type="secondary" style={styles.legend}>
                {t('demoCalendarClock.grid.legend')}
              </Text>
            )}
          </Col>
        </Row>
      </Spin>
    </Card>
  )
}

export default DemoCalendarClockScreen
