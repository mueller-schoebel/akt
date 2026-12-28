/**
 * Account registration screen (HAP-22, Account Mode).
 *
 * Preserves a pending claim across registration via the `redirect` query
 * param — `ClaimScreen` links here with its own path as `redirect`, so a
 * visitor who registers mid-claim lands back on the claim automatically.
 *
 * Reachable both org-scoped (`/kunde/:orgSlug/register`) and globally
 * (`/register`, no `orgSlug`) — see `LoginScreen`'s docstring for why.
 */

import { useState, type FormEvent } from 'react'
import { useParams, useSearchParams, useNavigate, Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuthToken } from '../../hooks/useAuthToken'
import { customerAccountService, CustomerAccountApiError } from '../../services/customerAccountService'
import { getSafeRedirectPath } from '../../utils/getSafeRedirectPath'
import { PageContainer, ScreenTitle, Card, Button, FormField } from '../../components'
import * as styles from './RegisterScreen.styles'

/**
 * Renders the registration form for the org in the current URL.
 * @returns The registration screen markup.
 */
export function RegisterScreen() {
  const { t } = useTranslation()
  const { orgSlug } = useParams<{ orgSlug: string }>()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { setToken } = useAuthToken()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  /**
   * Registers the account and redirects to the pending claim (if any) or the calendar.
   * @param event - The form submit event.
   */
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    setError(null)

    customerAccountService
      .register(email, password)
      .then((result) => {
        setToken(result.accessToken, result.account.email)
        navigate(getSafeRedirectPath(searchParams.get('redirect'), orgSlug ? `/kunde/${orgSlug}` : '/'))
      })
      .catch((err: unknown) => {
        const message =
          err instanceof CustomerAccountApiError
            ? t(`errors.${err.errorCode}`, t('errors.generic'))
            : t('errors.generic')
        setError(message)
      })
  }

  return (
    <PageContainer>
      <ScreenTitle title={t('account.registerTitle')} />
      <Card>
        <form onSubmit={handleSubmit}>
          <FormField
            label={t('account.emailLabel')}
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <FormField
            label={t('account.passwordLabel')}
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <Button type="submit" style={styles.submitButton}>
            {t('account.registerButton')}
          </Button>
          {error && (
            <p role="alert" style={styles.alert}>
              {error}
            </p>
          )}
        </form>
        <Link
          to={`${orgSlug ? `/kunde/${orgSlug}` : ''}/login${searchParams.toString() ? `?${searchParams.toString()}` : ''}`}
          style={styles.link}
        >
          {t('account.loginLink')}
        </Link>
      </Card>
    </PageContainer>
  )
}

export default RegisterScreen
