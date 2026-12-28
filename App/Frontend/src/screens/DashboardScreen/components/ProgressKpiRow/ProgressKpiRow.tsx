/**
 * ProgressKpiRow Component
 * KPI cards for one year (#1097, spec O1-O3): prize positions, units, value,
 * units drawn, and the delivery rate. Loads its own data, so it has its own
 * loading, error, and empty states.
 */

import { useTranslation } from 'react-i18next'
import { Alert, Card, Empty, Row } from 'antd'
import { useAuth } from '@shared/hooks'
import { translateApiError } from '@shared/utils'
import { KpiCard } from './components'
import { useDashboardProgress } from './hooks'
import { buildKpiCards } from './utils/buildKpiCards'

/** Props for {@link ProgressKpiRow}. */
interface ProgressKpiRowProps {
  /** The tombola year to show. */
  year: number
}

/**
 * Renders the KPI row for one year.
 * @param props - Component props.
 * @param props.year - The tombola year.
 * @returns The KPI row, a loading card, an error alert, or an empty state.
 */
export function ProgressKpiRow({ year }: ProgressKpiRowProps) {
  const { t } = useTranslation('shared')
  const { user } = useAuth()
  const { progress, loading, error } = useDashboardProgress(year)

  if (error) {
    const text = translateApiError(error, t('dashboard.progress.load_error'))
    return <Alert title={text} type="error" showIcon />
  }

  if (loading || !progress) {
    return <Card loading />
  }

  if (progress.item_count === 0 && !progress.has_draw) {
    return (
      <Card>
        <Empty description={t('dashboard.progress.empty', { year })} />
      </Card>
    )
  }

  return (
    <Row gutter={[16, 16]}>
      {buildKpiCards(progress, t, user?.currency ?? 'EUR').map(function ({ key, ...card }) {
        return <KpiCard key={key} {...card} />
      })}
    </Row>
  )
}
