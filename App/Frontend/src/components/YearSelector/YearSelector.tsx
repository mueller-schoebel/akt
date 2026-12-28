import { Select, Space, Typography, Spin } from 'antd'
import { CalendarOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useYear } from '@shared/context'
import { useIsMobile } from '@shared/hooks'
import { useState } from 'react'
import { styles } from './YearSelector.styles'

const { Text } = Typography

/** Props for the YearSelector component. */
export interface YearSelectorProps {
  /**
   * Forces the "Year:" label to render even on mobile, where it's
   * normally hidden to save header space. Used by MobileNavDrawer, which
   * has room for the full label.
   */
  showLabel?: boolean
}

/**
 * YearSelector - Dropdown component for selecting and changing the current year
 * Displays available years (current ± 10 years) and persists selection
 * @param props - Component props
 * @param props.showLabel - Forces the label to render even on mobile
 * @returns Component with year selection dropdown
 */
export default function YearSelector({ showLabel }: YearSelectorProps = {}) {
  const { t } = useTranslation('shared')
  const { currentYear, setYear, isLoading } = useYear()
  const { isMobile } = useIsMobile()
  const [isSaving, setIsSaving] = useState(false)

  // Generate year options (current year ± 10 years)
  const currentYearDate = new Date().getFullYear()
  const years: number[] = []
  for (let i = currentYearDate - 10; i <= currentYearDate + 10; i++) {
    years.push(i)
  }

  /**
   * Handles year selection change and updates application state
   * @param year - The selected year value
   * @returns Promise that resolves when year update completes
   */
  const handleYearChange = async (year: number) => {
    setIsSaving(true)
    try {
      await setYear(year)
    } catch (error) {
      console.error('Failed to change year:', error)
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <Space>
      <CalendarOutlined style={styles.calendarIcon} />
      {(showLabel || !isMobile) && <Text style={styles.label}>{t('common.year')}:</Text>}
      {isLoading || isSaving ? (
        <Spin size="small" />
      ) : (
        <Select
          aria-label={t('common.year')}
          value={currentYear}
          onChange={handleYearChange}
          style={styles.select}
          options={years.map((year) => ({
            label: year.toString(),
            value: year,
          }))}
        />
      )}
    </Space>
  )
}
