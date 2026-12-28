import { useState } from 'react'
import { Alert, Button } from 'antd'
import { useTranslation } from 'react-i18next'
import { useServiceWorkerUpdate } from '@shared/hooks/useServiceWorkerUpdate'
import type { ServiceWorkerUpdateOptions } from '@shared/hooks/useServiceWorkerUpdate'
import { theme } from '@shared/styles'

/** Props of {@link UpdatePrompt}. */
export interface UpdatePromptProps {
  /** Passed to the hook (tests); production uses the Vite env defaults. */
  options?: ServiceWorkerUpdateOptions
}

/**
 * Non-intrusive "new version available" notice (AT-287). Registers the service
 * worker and, when a new version waits, shows a small closable notice in the
 * bottom corner. Nothing reloads until the user clicks, so a running draw is
 * never interrupted; closing it keeps the old version until the next visit.
 * @param props - Component props.
 * @param props.options - Hook overrides for tests.
 * @returns The notice, or null.
 */
export function UpdatePrompt({ options }: UpdatePromptProps) {
  const { t } = useTranslation()
  const { updateAvailable, applyUpdate } = useServiceWorkerUpdate(options)
  const [dismissed, setDismissed] = useState(false)

  if (!updateAvailable || dismissed) return null

  return (
    <Alert
      role="status"
      type="info"
      showIcon
      closable
      onClose={() => setDismissed(true)}
      message={t('pwa.update.available')}
      action={
        <Button size="small" type="primary" onClick={applyUpdate}>
          {t('pwa.update.reload')}
        </Button>
      }
      style={{
        position: 'fixed',
        right: theme.spacing.md,
        bottom: theme.spacing.md,
        left: theme.spacing.md,
        marginLeft: 'auto',
        maxWidth: 420,
        zIndex: theme.zIndex.toast,
        boxShadow: theme.shadows.md,
      }}
    />
  )
}
