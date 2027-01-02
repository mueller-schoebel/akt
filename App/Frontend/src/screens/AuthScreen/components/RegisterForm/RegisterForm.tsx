import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSubmitLock } from '@shared/hooks/useSubmitLock'
import { Form, Input, Button, Alert } from 'antd'
import { UserOutlined, MailOutlined, LockOutlined, UserAddOutlined } from '@ant-design/icons'
import { useAuth } from '@shared/hooks'
import { translateApiError } from '@shared/utils'
import { AuthLayout } from '../AuthLayout'
import { AuthFormContainer } from '../AuthFormContainer'
import { styles } from './RegisterForm.styles'
import { getRegisterRules, getPasswordTooltipTitle } from './RegisterForm.rules'
import type { RegisterData } from '@shared/types/auth'

interface RegisterFormProps {
  onSwitchToLogin?: () => void
}

interface RegisterFormValues extends RegisterData {
  confirmPassword: string
}

/**
 * RegisterForm - Authentication form component for user registration.
 * Handles username, email, and password input with validation and account creation.
 * @param props - Component props.
 * @param props.onSwitchToLogin - Optional callback when user clicks "switch to login" link.
 * @returns Form layout with registration fields and submit button.
 */
export function RegisterForm({ onSwitchToLogin }: RegisterFormProps) {
  const { t } = useTranslation('shared')
  const { register } = useAuth()
  const [error, setError] = useState<string>('')
  const [form] = Form.useForm()

  const rules = getRegisterRules(t)

  /**
   * Handles form submission and registration process.
   * @param values - Registration form values with username, email, and password.
   */
  const handleSubmit = async (values: RegisterFormValues) => {
    setError('')

    try {
      const registerData: RegisterData = {
        username: values.username,
        email: values.email,
        password: values.password,
      }
      await register(registerData)
    } catch (err) {
      setError(translateApiError(err, t('auth.register.error_failed')))
    }
  }

  const [lockedSubmit, isLoading] = useSubmitLock(handleSubmit)

  const errorAlert = error ? (
    <Alert title={error} type="error" showIcon closable onClose={() => setError('')} />
  ) : null

  return (
    <AuthLayout>
      <AuthFormContainer
        title={t('auth.register.title')}
        subtitle={t('auth.register.subtitle')}
        errorAlert={errorAlert}
        onSwitchToLogin={onSwitchToLogin}
        switchToLoginText={t('auth.register.switch_to_login')}
        isLoading={isLoading}
      >
        <Form
          form={form}
          name="register"
          onFinish={lockedSubmit}
          layout="vertical"
          size="large"
          requiredMark={false}
          scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
        >
          <Form.Item
            name="username"
            label={t('auth.register.username_label')}
            rules={rules.username}
            tooltip={{
              title: t('auth.register.username_tooltip'),
              icon: <UserOutlined />,
            }}
          >
            <Input
              prefix={<UserOutlined />}
              placeholder={t('auth.register.username_placeholder')}
              autoComplete="username"
              disabled={isLoading}
            />
          </Form.Item>

          <Form.Item name="email" label={t('auth.register.email_label')} rules={rules.email}>
            <Input
              prefix={<MailOutlined />}
              placeholder={t('auth.register.email_placeholder')}
              autoComplete="email"
              disabled={isLoading}
            />
          </Form.Item>

          <Form.Item
            name="password"
            label={t('auth.register.password_label')}
            rules={rules.password}
            tooltip={{
              title: getPasswordTooltipTitle(t),
              placement: 'right',
            }}
          >
            <Input.Password
              prefix={<LockOutlined />}
              placeholder={t('auth.register.password_placeholder')}
              autoComplete="new-password"
              disabled={isLoading}
            />
          </Form.Item>

          <Form.Item
            name="confirmPassword"
            label={t('auth.register.confirm_password_label')}
            dependencies={['password']}
            rules={rules.confirmPassword(form)}
          >
            <Input.Password
              prefix={<LockOutlined />}
              placeholder={t('auth.register.confirm_password_placeholder')}
              autoComplete="new-password"
              disabled={isLoading}
            />
          </Form.Item>

          <Form.Item style={styles.submitFormItem}>
            <Button
              type="primary"
              htmlType="submit"
              loading={isLoading}
              icon={<UserAddOutlined />}
              block
              size="large"
              style={styles.submitButton}
            >
              {isLoading ? t('auth.register.submit_loading') : t('auth.register.submit_button')}
            </Button>
          </Form.Item>
        </Form>
      </AuthFormContainer>
    </AuthLayout>
  )
}
