/**
 * StatusCell Component - Renders status select for draw assignments
 * Stateless component that handles status selection (offen, verteilt, problem)
 */

import { Select, Space } from 'antd'
import { ClockCircleOutlined, CheckCircleOutlined, WarningOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from './StatusCell.styles'

interface StatusCellProps {
  /**
   * Current status value
   */
  value: string | null | undefined
  /**
   * Callback when status changes
   */
  onSave: (value: string) => Promise<void>
  /**
   * Whether the save operation is in progress
   */
  isLoading: boolean
  /**
   * Shows the status without allowing a change (read-only draws permission, AT-353)
   */
  readOnly?: boolean
}

/**
 * StatusCell - Renders a Select component for status management
 * Changes are saved immediately on selection
 * @param root0 - Component props
 * @param root0.value - Current status value (offen, verteilt, or problem)
 * @param root0.onSave - Async callback when status is changed
 * @param root0.isLoading - Whether a save operation is in progress
 * @param root0.readOnly - Shows the status without allowing a change
 * @returns React element rendering the status cell with icon
 */
export function StatusCell({ value, onSave, isLoading, readOnly = false }: StatusCellProps) {
  const { t } = useTranslation('shared')

  /**
   * Handles status change and saves the new status
   * @param val - The new status value
   * @returns Promise that resolves when save operation completes
   */
  const handleChange = async (val: string) => {
    await onSave(val)
  }

  return (
    <Select
      aria-label={t('draw.results.col_status')}
      value={value}
      onChange={handleChange}
      loading={isLoading}
      disabled={isLoading || readOnly}
      style={styles.select}
    >
      <Select.Option value="offen">
        <Space>
          <ClockCircleOutlined style={styles.iconOpen} />
          {t('draw.results.status_open')}
        </Space>
      </Select.Option>
      <Select.Option value="verteilt">
        <Space>
          <CheckCircleOutlined style={styles.iconSuccess} />
          {t('draw.results.status_distributed')}
        </Space>
      </Select.Option>
      <Select.Option value="problem">
        <Space>
          <WarningOutlined style={styles.iconProblem} />
          {t('draw.results.status_problem')}
        </Space>
      </Select.Option>
    </Select>
  )
}
