/**
 * BlockQuantitySummary Component - Shows total / assigned / available quantity for block assignments
 * Dumb component that receives all data as props
 */

import { Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { theme } from '@shared/styles'

/** Props for BlockQuantitySummary. */
export interface BlockQuantitySummaryProps {
  /** Total quantity of the item that can be distributed over blocks. */
  total: number
  /** Quantity already assigned to blocks. */
  assigned: number
}

/**
 * BlockQuantitySummary - Renders the total, assigned and (colored) remaining quantity plus an over-limit warning.
 * @param props - Component props.
 * @returns React element.
 */
export function BlockQuantitySummary(props: BlockQuantitySummaryProps) {
  const { total, assigned } = props
  const { t } = useTranslation('shared')
  const { Text } = Typography
  const available = total - assigned

  return (
    <>
      <div>
        <Text type="secondary">{t('items.block_table.total', { count: total })} | </Text>
        <Text type="secondary">{t('items.block_table.assigned', { count: assigned })} | </Text>
        <Text
          strong
          style={{
            color: available >= 0 ? theme.colors.statusSuccess : theme.colors.statusError,
          }}
        >
          {t('items.block_table.available', { count: available })}
        </Text>
      </div>

      {available < 0 && <Text type="danger">{t('items.block_table.overlimit_warning')}</Text>}
    </>
  )
}
