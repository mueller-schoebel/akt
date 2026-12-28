/**
 * Login screen (HAP-22, Account Mode).
 *
 * Preserves a pending claim across login via the `redirect` query param —
 * see RegisterScreen's docstring for the same mechanism.
 *
 * Reachable both org-scoped (`/kunde/:orgSlug/login`) and globally
 * (`/login`, no `orgSlug`) — the global route exists so a visitor who
 * lands on a slug-less/broken link (`LandingScreen`) can still sign in.
 * With no `orgSlug` and no `redirect`, login falls back to `/`, where
 * `LandingScreen` resolves where to go next from the account's linked orgs.
 */

import { useState, type FormEvent } from 'react'
import { useParams, useSearchParams, useNavigate, Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuthToken } from '../../hooks/useAuthToken'
import { customerAccountService, CustomerAccountApiError } from '../../services/customerAccountService'
import { getSafeRedirectPath } from '../../utils/getSafeRedirectPath'
import { PageContainer, ScreenTitle, Card, Button, FormField } from '../../components'
import * as styles from './LoginScreen.styles'

/**
 * Renders the login form for the org in the current URL.
 * @returns The login screen markup.
 */
export function LoginScreen() {
  const { t } = useTranslation()
  const { orgSlug } = useParams<{ orgSlug: string }>()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { setToken } = useAuthToken()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  /**
   * Logs in and redirects to the pending claim (if any) or the calendar.
   * @param event - The form submit event.
   */
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    setError(null)

    customerAccountService
      .login(email, password)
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
      <ScreenTitle title={t('account.loginTitle')} />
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
            {t('account.loginButton')}
          </Button>
          {error && (
            <p role="alert" style={styles.alert}>
              {error}
            </p>
          )}
        </form>
        <Link
          to={`${orgSlug ? `/kunde/${orgSlug}` : ''}/register${searchParams.toString() ? `?${searchParams.toString()}` : ''}`}
          style={styles.link}
        >
          {t('account.registerLink')}
        </Link>
      </Card>
    </PageContainer>
  )
}

export default LoginScreen
