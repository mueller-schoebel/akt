import { useState } from 'react'
import { Button, Modal, Typography } from 'antd'
import { DownloadOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useInstallPrompt } from '@shared/hooks/useInstallPrompt'
import { theme } from '@shared/styles'

/**
 * Header control to install the admin app as a PWA (AT-286). Icon-only button
 * that only exists while installing makes sense: with the browser's native
 * prompt (Android/Desktop Chromium) it opens that dialog; on iOS Safari, which
 * has no prompt API, it opens a hint modal explaining "Zum Home-Bildschirm".
 * Renders nothing when already installed or when nothing can be offered. Sits on
 * the dark header, so the icon uses the on-dark text colour.
 * @returns The install button (plus iOS hint modal), or null.
 */
export function InstallPrompt() {
  const { t } = useTranslation()
  const { status, promptInstall } = useInstallPrompt()
  const [hintOpen, setHintOpen] = useState(false)

  if (status !== 'available' && status !== 'ios') return null

  /** Starts the native prompt or shows the iOS hint, depending on the platform. */
  const handleClick = () => {
    if (status === 'ios') setHintOpen(true)
    else void promptInstall()
  }

  return (
    <>
      <Button
        type="text"
        icon={<DownloadOutlined />}
        onClick={handleClick}
        style={{ color: theme.colors.textOnDark }}
        title={t('pwa.install.action')}
        aria-label={t('pwa.install.action')}
      />
      <Modal
        open={hintOpen}
        title={t('pwa.install.ios_title')}
        onCancel={() => setHintOpen(false)}
        footer={
          <Button type="primary" onClick={() => setHintOpen(false)}>
            {t('pwa.install.ios_close')}
          </Button>
        }
      >
        <Typography.Paragraph>{t('pwa.install.ios_intro')}</Typography.Paragraph>
        <ol>
          <li>{t('pwa.install.ios_step_share')}</li>
          <li>{t('pwa.install.ios_step_add')}</li>
          <li>{t('pwa.install.ios_step_confirm')}</li>
        </ol>
      </Modal>
    </>
  )
}
