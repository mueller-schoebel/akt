/**
 * MetricsPage Component
 * The Super Admin's metrics page: a plain list of independent sections. Each
 * section loads its own data below `/api/admin/metrics`, so one failure does
 * not blank the others. To add figures (e.g. sign-in attempts or errors over
 * time), add a section component here and an endpoint next to the existing one.
 */

import { Space } from 'antd'
import { OrganizationMetricsSection } from './components'
import * as styles from './MetricsPage.styles'

/**
 * Renders every metrics section below each other.
 * @returns The metrics page.
 */
export function MetricsPage() {
  return (
    <Space orientation="vertical" size="middle" style={styles.page}>
      <OrganizationMetricsSection />
    </Space>
  )
}
