/**
 * CustomerOriginTag Component
 * Shows whether a customer's data was entered by the organizer or by the customer in the app.
 */

import { Tag } from 'antd'
import { useTranslation } from 'react-i18next'
import type { CustomerDataOrigin } from '@shared/types'
import { styles } from './CustomerOriginTag.styles'

/**
 * Props for CustomerOriginTag component
 * origin - The customer's `data_origin`; empty if unknown
 */
export interface CustomerOriginTagProps {
  origin?: CustomerDataOrigin | null
}

/**
 * CustomerOriginTag Component
 *
 * An unknown origin is shown as such: hiding it would look like a missing marker.
 * @param props - Component props
 * @param props.origin - Who created the customer, if known
 * @returns The tag naming the origin
 */
export function CustomerOriginTag({ origin }: CustomerOriginTagProps) {
  const { t } = useTranslation('shared')
  if (origin === 'customer') {
    return (
      <Tag color="blue" style={styles.tag}>
        {t('renderers.customer_origin.customer')}
      </Tag>
    )
  }
  return (
    <Tag style={styles.tag}>
      {origin === 'organizer'
        ? t('renderers.customer_origin.organizer')
        : t('renderers.customer_origin.unknown')}
    </Tag>
  )
}
