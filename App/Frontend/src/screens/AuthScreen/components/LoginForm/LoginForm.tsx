import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Form, Input, Button, Alert } from 'antd'
import { UserOutlined, LockOutlined, LoginOutlined, BankOutlined, ExperimentOutlined } from '@ant-design/icons'
import { useAuth } from '@shared/hooks'
import { demoService } from '@shared/services/demo/demoService'
import { translateApiError } from '@shared/utils'
import { AuthLayout } from '../AuthLayout'
import { AuthFormContainer } from '../AuthFormContainer'
import { styles } from './LoginForm.styles'
import type { LoginCredentials } from '@shared/types/auth'

interface LoginFormProps {
  onSwitchToRegister?: () => void
}

/**
 * LoginForm - Authentication form component for user login
 * Handles username/email and password input with form validation and submission
 * @param root0 - Component props
 * @param root0.onSwitchToRegister - Optional callback when user clicks "switch to register" link
 * @returns Form layout with login fields and submit button
 */
export function LoginForm({ onSwitchToRegister }: LoginFormProps) {
  const { t } = useTranslation('shared')
  const { login, startDemo } = useAuth()
  const [error, setError] = useState<string>('')
  const [isLoading, setIsLoading] = useState(false)
  const [isDemoLoading, setIsDemoLoading] = useState(false)
  const [isDemoEnabled, setIsDemoEnabled] = useState(false)
  const [form] = Form.useForm()
  const isMountedRef = useRef(true)

  useEffect(() => {
    isMountedRef.current = true
    return () => {
      isMountedRef.current = false
    }
  }, [])

  useEffect(() => {
    // Checked once on mount, unauthenticated — decides whether to show
    // the "Demo ausprobieren" button at all. The backend re-enforces the
    // same toggle inside POST /api/demo/start regardless (defense in
    // depth); this is purely a UI decision. If the check itself fails
    // (e.g. a network hiccup), default to hidden rather than showing a
    // button that would then likely fail too.
    demoService
      .getStatus()
      .then((enabled) => {
        if (isMountedRef.current) {
          setIsDemoEnabled(enabled)
        }
      })
      .catch(() => {
        if (isMountedRef.current) {
          setIsDemoEnabled(false)
        }
      })
  }, [])

  /**
   * Handles form submission and login process
   * @param values - Login form values with username and password
   * @returns Promise that resolves when login completes or fails
   */
  const handleSubmit = async (values: LoginCredentials) => {
    setError('')
    setIsLoading(true)

    try {
      await login(values)
      // Nach erfolgreichem Login wird durch AuthContext umgeleitet
    } catch (err) {
      if (isMountedRef.current) {
        setError(translateApiError(err, t('auth.login_failed')))
      }
    } finally {
      if (isMountedRef.current) {
        setIsLoading(false)
      }
    }
  }

  /**
   * Handles the "Demo ausprobieren" click: logs straight into the shared
   * demo org with no credentials, mirroring `handleSubmit`'s error handling.
   * @returns Promise that resolves when the demo start completes or fails
   */
  const handleDemoStart = async () => {
    setError('')
    setIsDemoLoading(true)

    try {
      await startDemo()
    } catch (err) {
      if (isMountedRef.current) {
        setError(translateApiError(err, t('auth.demo_start_failed')))
      }
    } finally {
      if (isMountedRef.current) {
        setIsDemoLoading(false)
      }
    }
  }

  const errorAlert = error ? (
    <Alert title={error} type="error" showIcon closable onClose={() => setError('')} />
  ) : null

  return (
    <AuthLayout>
      <AuthFormContainer
        title={t('auth.login.title')}
        subtitle={t('auth.login.subtitle')}
        errorAlert={errorAlert}
        onSwitchToRegister={onSwitchToRegister}
        switchToRegisterText={t('auth.login.switch_to_register')}
        isLoading={isLoading || isDemoLoading}
      >
        <Form
          form={form}
          name="login"
          onFinish={handleSubmit}
          layout="vertical"
          size="large"
          requiredMark={false}
          scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
        >
          <Form.Item
            name="username"
            label={t('auth.login.username_or_email')}
            rules={[{ required: true, message: t('auth.login.username_required') }]}
          >
            <Input
              prefix={<UserOutlined />}
              placeholder={t('auth.login.username_or_email_placeholder')}
              autoComplete="username"
              disabled={isLoading || isDemoLoading}
            />
          </Form.Item>
          <Form.Item name="org_slug" label={t('auth.login.org_slug_label')}>
            <Input
              prefix={<BankOutlined />}
              placeholder={t('auth.login.org_slug_placeholder')}
              autoComplete="organization"
              disabled={isLoading || isDemoLoading}
            />
          </Form.Item>

          <Form.Item
            name="password"
            label={t('auth.login.password_label')}
            rules={[{ required: true, message: t('auth.login.password_required') }]}
          >
            <Input.Password
              prefix={<LockOutlined />}
              placeholder={t('auth.login.password_placeholder')}
              autoComplete="current-password"
              disabled={isLoading || isDemoLoading}
            />
          </Form.Item>

          <Form.Item style={styles.submitFormItem}>
            <Button
              type="primary"
              htmlType="submit"
              loading={isLoading}
              disabled={isDemoLoading}
              icon={<LoginOutlined />}
              block
              size="large"
              style={styles.submitButton}
            >
              {isLoading ? t('auth.login.submit_loading') : t('auth.login.submit_button')}
            </Button>
          </Form.Item>

          {isDemoEnabled && (
            <Form.Item style={styles.demoFormItem}>
              <Button
                type="default"
                loading={isDemoLoading}
                disabled={isLoading}
                icon={<ExperimentOutlined />}
                block
                size="large"
                onClick={handleDemoStart}
              >
                {isDemoLoading ? t('auth.login.try_demo_loading') : t('auth.login.try_demo_button')}
              </Button>
            </Form.Item>
          )}
        </Form>
      </AuthFormContainer>
    </AuthLayout>
  )
}
