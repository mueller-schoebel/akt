/**
 * ContactRenderer Component
 * Displays email and phone contact information
 * Dumb component - renders only props
 */

import { Typography } from 'antd'

const { Text } = Typography

/**
 * Props for ContactRenderer component
 * email - Email address
 * phone - Phone number
 */
export interface ContactRendererProps {
  email?: string | null
  phone?: string | null
}

/**
 * ContactRenderer Component
 *
 * Displays email and phone contact information in separate lines.
 * Returns a dash if no contact information is available.
 * @param props - Component props
 * @param props.email - Email address to display
 * @param props.phone - Phone number to display
 * @returns Contact information display or placeholder
 */
export function ContactRenderer({ email, phone }: ContactRendererProps) {
  if (!email && !phone) {
    return <Text type="secondary">-</Text>
  }

  return (
    <div>
      {email && <div>{email}</div>}
      {phone && <div>{phone}</div>}
    </div>
  )
}
