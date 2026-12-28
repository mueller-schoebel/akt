/**
 * FormErrorAlert Component
 * Reusable error message display with dismiss action
 * Dumb component - accepts all state as props
 */

import { Alert } from 'antd'
import { useTranslation } from 'react-i18next'
import { styles } from './FormErrorAlert.styles'

/**
 * FormErrorAlertProps - Props for FormErrorAlert component
 */
export interface FormErrorAlertProps {
  error?: string | null
  onDismiss?: () => void
}

/**
 * FormErrorAlert - Reusable error message display with dismiss action
 * Dumb component that accepts all state as props
 * @param root0 - Component props
 * @param root0.error - Error message to display (if null/undefined, component returns null)
 * @param root0.onDismiss - Optional callback when error is dismissed
 * @returns Alert component with error message or null
 */
export function FormErrorAlert({ error, onDismiss }: FormErrorAlertProps) {
  const { t } = useTranslation('shared')

  if (!error) return null

  return (
    <Alert
      title={t('common.error')}
      description={error}
      type="error"
      showIcon
      closable={!!onDismiss}
      onClose={onDismiss}
      style={styles.alert}
    />
  )
}
