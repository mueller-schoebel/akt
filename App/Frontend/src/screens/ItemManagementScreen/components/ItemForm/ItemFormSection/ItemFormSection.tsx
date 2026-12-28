/**
 * ItemFormSection Component - Groups form fields with optional title
 * Dumb component for consistent form section styling
 */

import type { ReactNode } from 'react'
import { Space, Divider } from 'antd'
import { styles } from './ItemFormSection.styles'

interface ItemFormSectionProps {
  /**
   * Optional section title
   */
  title?: string
  /**
   * Form field children
   */
  children: ReactNode
  /**
   * Optional gutter between children (default: 'large')
   */
  gutter?: 'small' | 'middle' | 'large'
}

/**
 * ItemFormSection - Groups form fields with consistent spacing and optional title
 * @param root0 - Component props
 * @param root0.title - Optional section title
 * @param root0.children - Form field children elements
 * @param root0.gutter - Optional spacing between children ('small', 'middle', or 'large')
 * @returns React element rendering a form section with optional title and spacing
 */
export function ItemFormSection({ title, children, gutter = 'large' }: ItemFormSectionProps) {
  const gutterMap = { small: 8, middle: 16, large: 24 }

  return (
    <>
      {title && (
        <>
          <Divider>{title}</Divider>
        </>
      )}
      <Space orientation="vertical" size={gutterMap[gutter]} style={styles.section}>
        {children}
      </Space>
    </>
  )
}
