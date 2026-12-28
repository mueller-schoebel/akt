/**
 * DemoCalendarClockScreen Component
 * Lets a demo visitor move the simulated Advent date live during a presentation (HAP-26).
 */

import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, Card, Col, Row, Spin, Typography } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import { calendarClockService } from '@shared/services/calendarClock'
import { translateApiError } from '@shared/utils'
import { DayGrid, StatusPanel } from './components'
import * as styles from './DemoCalendarClockScreen.styles'

const { Text } = Typography

const LAST_GRID_DAY = 24
const DECEMBER = 11

/**
 * Parses an ISO `YYYY-MM-DD` string as a local date.
 * @param isoDate - The stored simulated_date, or null.
 * @returns The date, or null if there is no override.
 */
function parseIsoDate(isoDate: string | null): Date | null {
  if (!isoDate) return null
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(year, month - 1, day)
}

/**
 * Returns the grid day of a date.
 * @param date - The date to locate, or null.
 * @param year - The year whose December the grid shows.
 * @returns The day (1-24), or null if the date is not a grid day.
 */
function gridDay(date: Date | null, year: number): number | null {
  if (!date || date.getFullYear() !== year || date.getMonth() !== DECEMBER) return null
  return date.getDate() <= LAST_GRID_DAY ? date.getDate() : null
}

/**
 * DemoCalendarClockScreen - reads and updates the demo org's calendar-clock override.
 * @returns The demo calendar clock screen.
 */
export function DemoCalendarClockScreen() {
  const { t } = useTranslation('shared')

  const [realDate] = useState(() => new Date())
  const [simulatedDate, setSimulatedDate] = useState<Date | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadStatus = useCallback(async function () {
    setLoading(true)
    setError(null)
    try {
      const stored = await calendarClockService.getSimulatedDate()
      setSimulatedDate(parseIsoDate(stored))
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
   * Persists a new simulated day, formatted as `YYYY-12-DD` for the real current year (UTC, like the backend).
   * @param newDay - The day-of-month to set (1-24).
   */
  const saveDay = async (newDay: number) => {
    setError(null)
    try {
      const isoDate = `${new Date().getUTCFullYear()}-12-${String(newDay).padStart(2, '0')}`
      const saved = await calendarClockService.setSimulatedDate(isoDate)
      setSimulatedDate(parseIsoDate(saved))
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
      setSimulatedDate(parseIsoDate(saved))
    } catch (err: unknown) {
      setError(translateApiError(err, t('demoCalendarClock.saveError')))
    }
  }

  const year = realDate.getFullYear()
  const realDay = gridDay(realDate, year)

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
            <DayGrid
              selectedDay={gridDay(simulatedDate, year)}
              realDay={realDay}
              disabled={loading}
              onSelect={saveDay}
            />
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
