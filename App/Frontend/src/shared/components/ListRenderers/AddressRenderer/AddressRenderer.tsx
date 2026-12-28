/**
 * AddressRenderer Component
 * Displays street, postal code, and city information
 * Dumb component - renders only props
 */

import { Typography } from 'antd'

const { Text } = Typography

/**
 * Props for AddressRenderer component
 * street - Street name
 * city - City name
 * postalCode - Postal code or ZIP code
 * houseNumber - House number or building number
 */
export interface AddressRendererProps {
  street?: string | null
  city?: string | null
  postalCode?: string | null
  houseNumber?: string | null
}

/**
 * AddressRenderer Component
 *
 * Displays street, postal code, and city information in a readable format.
 * Returns a dash if no address information is available.
 * @param props - Component props
 * @param props.street - Street name
 * @param props.city - City name
 * @param props.postalCode - Postal code or ZIP code
 * @param props.houseNumber - House number or building number
 * @returns Address display component or placeholder
 */
export function AddressRenderer({ street, city, postalCode, houseNumber }: AddressRendererProps) {
  const hasAddress = street || city || postalCode

  if (!hasAddress) {
    return <Text type="secondary">-</Text>
  }

  return (
    <div>
      {street && (
        <div>
          {street} {houseNumber ? houseNumber : ''}
        </div>
      )}
      {(postalCode || city) && (
        <Text type="secondary">{[postalCode, city].filter(Boolean).join(' ')}</Text>
      )}
    </div>
  )
}
