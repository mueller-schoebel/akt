import { useTranslation } from 'react-i18next'
import { getEnvConfig } from '@shared/utils'
import * as styles from './EnvironmentBanner.styles'

/** Props for {@link EnvironmentBanner}. */
export interface EnvironmentBannerProps {
  /**
   * Absolute URL of the production system. Defaults to the build-time
   * `VITE_PRODUCTION_URL`, which is set only on non-production deployments.
   */
  productionUrl?: string
}

/**
 * Normalises a configured URL and rejects anything that is not plain http(s),
 * so a misconfigured value can never turn the link into a `javascript:` URL.
 * @param value - Raw configured value.
 * @returns The normalised URL, or `null` if empty, unparsable or not http(s).
 */
function toSafeUrl(value: string): string | null {
  try {
    const url = new URL(value)
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null
  } catch {
    return null
  }
}

/**
 * Thin, conspicuous strip above the app header that points visitors of a
 * non-production deployment (e.g. the test environment on the old address)
 * to the production system. Renders nothing when no valid production URL is
 * configured, so production builds show no banner.
 * @param props - Component props.
 * @param props.productionUrl - Absolute URL of the production system.
 * @returns The banner, or `null` when there is nothing to point to.
 */
export function EnvironmentBanner({ productionUrl }: EnvironmentBannerProps) {
  const { t } = useTranslation('shared')
  const configured = productionUrl ?? getEnvConfig().productionUrl
  const href = configured ? toSafeUrl(configured) : null

  if (!href) {
    return null
  }

  return (
    <div role="status" style={styles.banner}>
      {t('environment_banner.message')}{' '}
      <a href={href} style={styles.link}>
        {configured}
      </a>
    </div>
  )
}

export default EnvironmentBanner
