import type { ReactNode } from 'react'
import { Space, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { styles } from './AuthFormContainer.styles'

const { Text, Link } = Typography

interface AuthFormContainerProps {
  /**
   * The main heading/title of the form
   */
  title: string
  /**
   * Subtitle/description text
   */
  subtitle: string
  /**
   * The form content (form fields, submit button, etc.)
   */
  children: ReactNode
  /**
   * Optional callback when user clicks "switch to register" link
   */
  onSwitchToRegister?: () => void
  /**
   * Optional callback when user clicks "switch to login" link
   */
  onSwitchToLogin?: () => void
  /**
   * Optional text for the switch link (for register)
   */
  switchToRegisterText?: string
  /**
   * Optional text for the switch link (for login)
   */
  switchToLoginText?: string
  /**
   * Whether the form is currently loading/submitting
   */
  isLoading?: boolean
  /**
   * Error alert content (if any) to display at top of form
   */
  errorAlert?: ReactNode
}

/**
 * AuthFormContainer Component - Form content wrapper for auth screens
 *
 * Provides consistent structure for auth form content:
 * - Title and subtitle
 * - Error alert
 * - Form fields
 * - Switch link (login ↔ register)
 * @param root0 - Component props
 * @param root0.title - The main heading/title of the form
 * @param root0.subtitle - Subtitle/description text
 * @param root0.children - The form content (form fields, submit button, etc.)
 * @param root0.onSwitchToRegister - Optional callback when user clicks "switch to register" link
 * @param root0.onSwitchToLogin - Optional callback when user clicks "switch to login" link
 * @param root0.switchToRegisterText - Optional text for the switch link (for register)
 * @param root0.switchToLoginText - Optional text for the switch link (for login)
 * @param root0.isLoading - Whether the form is currently loading/submitting
 * @param root0.errorAlert - Error alert content (if any) to display at top of form
 * @returns Form container layout with title, error alert, content, and switch link
 */
export function AuthFormContainer({
  title,
  subtitle,
  children,
  onSwitchToRegister,
  onSwitchToLogin,
  switchToRegisterText,
  switchToLoginText,
  isLoading = false,
  errorAlert,
}: AuthFormContainerProps) {
  const { t } = useTranslation('shared')

  const registerText = switchToRegisterText || t('auth.login.switch_to_register')
  const loginText = switchToLoginText || t('auth.register.switch_to_login')

  return (
    <Space orientation="vertical" size="large" style={styles.container}>
      {/* Title and subtitle */}
      <div>
        <Typography.Title level={2} style={styles.title}>
          {title}
        </Typography.Title>
        <Text type="secondary">{subtitle}</Text>
      </div>

      {/* Error alert */}
      {errorAlert}

      {/* Form content */}
      {children}

      {/* Switch link */}
      {(onSwitchToRegister || onSwitchToLogin) && (
        <div style={styles.switchLinkContainer}>
          <Text type="secondary">
            {onSwitchToRegister && `${t('auth.no_account')} `}
            {onSwitchToLogin && `${t('auth.already_have_account')} `}
            {onSwitchToRegister && (
              <Link onClick={onSwitchToRegister} disabled={isLoading}>
                {registerText}
              </Link>
            )}
            {onSwitchToLogin && (
              <Link onClick={onSwitchToLogin} disabled={isLoading}>
                {loginText}
              </Link>
            )}
          </Text>
        </div>
      )}
    </Space>
  )
}
