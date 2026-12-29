/**
 * LateClaimTag Component
 * Marks a winning number that was claimed in the customer app after the year's draw.
 */

import { Tag } from 'antd'
import { ClockCircleOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from './LateClaimTag.styles'

/**
 * Props for LateClaimTag component
 * claimedAt - The number's `late_claimed_at` (ISO 8601 with offset); empty if not claimed late
 */
export interface LateClaimTagProps {
  claimedAt?: string | null
}

/**
 * LateClaimTag Component
 *
 * Display only: the marker lets admins check the prize, it decides nothing.
 * @param props - Component props
 * @param props.claimedAt - When the number was claimed after the draw, if it was
 * @returns The tag with the claim date, or null for a number that was not claimed late
 */
export function LateClaimTag({ claimedAt }: LateClaimTagProps) {
  const { t, i18n } = useTranslation('shared')
  if (!claimedAt) return null
  return (
    <Tag color="orange" icon={<ClockCircleOutlined />} style={styles.tag}>
      {t('renderers.winning_numbers.late_claim', {
        date: new Date(claimedAt).toLocaleDateString(i18n.language),
      })}
    </Tag>
  )
}
