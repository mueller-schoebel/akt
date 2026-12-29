import { App, Button, Tooltip } from 'antd'
import { LinkOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import * as styles from '../App.styles'

/**
 * Header button that copies the address of the current view (#181). Needed because the
 * installed app runs standalone, without an address bar.
 * @returns The icon button.
 */
export function CopyLinkButton() {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()

  /** Copies the current address and reports the outcome. */
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      message.success(t('share.link_copied'))
    } catch {
      // No clipboard outside a secure context, or the browser denied access.
      message.error(t('share.copy_failed'))
    }
  }

  return (
    <Tooltip title={t('share.copy_link')}>
      <Button
        type="text"
        icon={<LinkOutlined />}
        onClick={copy}
        style={styles.headerMenuButton}
        aria-label={t('share.copy_link')}
      />
    </Tooltip>
  )
}
