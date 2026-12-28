/**
 * PricesRenderer Component
 * Formats and displays prices with currency
 * Dumb component - renders only props
 */

import { Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { formatCurrency } from '@shared/utils'

const { Text } = Typography

/**
 * Props for PricesRenderer component
 * unitPrice - Price per unit
 * totalPrice - Total price (e.g., unit price × quantity)
 * currency - ISO 4217 currency code (e.g., 'EUR', 'USD')
 */
export interface PricesRendererProps {
  unitPrice?: number
  totalPrice?: number
  currency: string
}

/**
 * PricesRenderer Component
 *
 * Formats and displays unit and total prices, each in the format customary
 * for the given currency (independent of the UI's display language).
 * Shows a dash for missing or invalid prices.
 * @param props - Component props
 * @param props.unitPrice - Price per unit to display
 * @param props.totalPrice - Total price to display
 * @param props.currency - ISO 4217 currency code (e.g., 'EUR', 'USD')
 * @returns Formatted price display or placeholder
 */
export function PricesRenderer({ unitPrice, totalPrice, currency }: PricesRendererProps) {
  const { t } = useTranslation('shared')

  return (
    <div>
      {unitPrice !== undefined && (
        <div>
          <Text strong>{formatCurrency(unitPrice, currency)}</Text>
        </div>
      )}
      {totalPrice !== undefined && (
        <div>
          <Text type="secondary">
            {formatCurrency(totalPrice, currency)} {t('renderers.prices.total_suffix')}
          </Text>
        </div>
      )}
      {unitPrice === undefined && totalPrice === undefined && <Text type="secondary">-</Text>}
    </div>
  )
}
