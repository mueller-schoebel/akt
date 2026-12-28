import { useTranslation } from 'react-i18next'
import { useYear } from '@shared/context'
import { useYearHasDraw } from '@shared/hooks'
import { DrawResults } from './components'
import { Alert, Collapse, Space } from 'antd'
import { TrophyOutlined } from '@ant-design/icons'
import { YearMetadataScreen } from '../YearMetadataScreen'

/**
 * DrawScreen - Combined year-metadata and draw management screen (AT-136).
 *
 * Shows the year-metadata form above the draw results/execution section, so
 * an admin fills in the required per-year configuration before starting a
 * draw rather than discovering it's missing only after clicking "start" —
 * the actual gate is server-side (`draw.year_metadata_missing`) and
 * mirrored client-side via `useYearMetadataStatus` inside `DrawResults`,
 * this ordering is just what makes the requirement discoverable.
 *
 * Once a draw exists for the year (`useYearHasDraw`), the metadata form is
 * no longer the primary action — it's collapsed into an Ant Design
 * `Collapse` above the results so the results are what the eye lands on,
 * per UX feedback on PR #430. Before a draw exists, it stays expanded since
 * filling it in is the actual next action.
 * @returns Draw screen with year metadata, draw results, or a year-selection alert
 */
export function DrawScreen() {
  const { t } = useTranslation('shared')
  const { currentYear } = useYear()
  const { hasDraw } = useYearHasDraw(currentYear ?? 0)

  if (!currentYear) {
    return (
      <Alert
        title={t('draw.select_year_message')}
        description={t('draw.select_year_desc')}
        type="warning"
        showIcon
      />
    )
  }

  return (
    <Space orientation="vertical" size="large" style={{ width: '100%' }}>
      {hasDraw ? (
        <Collapse
          items={[
            {
              key: 'year-metadata',
              label: (
                <Space>
                  <TrophyOutlined />
                  <span>
                    {t('year_metadata.title')} {currentYear}
                  </span>
                </Space>
              ),
              children: <YearMetadataScreen />,
            },
          ]}
        />
      ) : (
        <YearMetadataScreen />
      )}
      <DrawResults year={currentYear} />
    </Space>
  )
}
