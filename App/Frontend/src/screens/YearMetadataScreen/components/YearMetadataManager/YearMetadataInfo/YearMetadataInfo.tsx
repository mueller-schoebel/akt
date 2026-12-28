/* eslint-disable jsdoc/require-jsdoc */
import { Popover, Typography } from 'antd'
import { InfoCircleOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import * as styles from '../YearMetadataManager.styles'

const { Paragraph } = Typography

export interface YearMetadataInfoProps {
  t: TFunction
}

/**
 * YearMetadataInfo - Info icon that reveals the metadata explanation on hover.
 *
 * Shown next to the card title rather than as a permanent banner (per UX
 * feedback on PR #430) — the explanation is only useful the first time an
 * admin sees the form, so it shouldn't take up vertical space on every visit.
 * @param props - Component props.
 * @returns React element.
 */
export function YearMetadataInfo(props: YearMetadataInfoProps) {
  const { t } = props
  return (
    <Popover
      title={t('year_metadata.what_is_title')}
      content={
        <div style={styles.infoPopoverContent}>
          <Paragraph style={styles.paragraphWithMargin}>
            {t('year_metadata.what_is_desc')}
          </Paragraph>
          <ul style={styles.unorderedList}>
            <li>
              <strong>{t('year_metadata.highest_ticket_number_label')}:</strong>{' '}
              {t('year_metadata.highest_ticket_number_desc')}
            </li>
            <li>
              <strong>{t('year_metadata.max_double_winners_label')}:</strong>{' '}
              {t('year_metadata.max_double_winners_desc')}
            </li>
            <li>
              <strong>{t('year_metadata.max_triple_winners_label')}:</strong>{' '}
              {t('year_metadata.max_triple_winners_desc')}
            </li>
          </ul>
        </div>
      }
    >
      <InfoCircleOutlined style={styles.infoIcon} />
    </Popover>
  )
}
