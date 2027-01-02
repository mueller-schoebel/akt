/**
 * PersonExportAction Component
 * Icon-only row action that downloads the GDPR (Art. 15/20) export of one customer or donor
 * after a confirmation that explains what is and is not part of the export.
 */

import { App, Button } from 'antd'
import { DownloadOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { HelpTooltip } from '@components/HelpTooltip'
import { downloadPersonExport, type PersonExportKind } from '@shared/services/export'
import { translateApiError } from '@shared/utils'
import { analyticsService } from '@shared/services/analytics'

/**
 * Props for PersonExportAction.
 */
export interface PersonExportActionProps {
  kind: PersonExportKind
  personId: number
}

/**
 * Renders the "export personal data" row action with a confirm modal.
 * @param props - Component props.
 * @param props.kind - Whether the row is a customer or a donor.
 * @param props.personId - Id of the row's person.
 * @returns The icon-only action button.
 */
export function PersonExportAction({ kind, personId }: PersonExportActionProps) {
  const { t } = useTranslation('shared')
  const { modal, message } = App.useApp()
  const label = t('person_export.action')

  /**
   * Downloads the export and reports success or a translated error.
   * @returns Resolves once the download finished or failed.
   */
  const runExport = async () => {
    try {
      await downloadPersonExport(kind, personId)
      analyticsService.trackEvent('export_used', { export_type: 'person' })
      message.success(t('person_export.success'))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('person_export.error')))
    }
  }

  /**
   * Opens the confirm modal that explains the export scope.
   * @returns The modal handle.
   */
  const confirm = () =>
    modal.confirm({
      title: t('person_export.confirm_title'),
      content: (
        <>
          <p>{t('person_export.confirm_intro')}</p>
          <p>{t(kind === 'customer' ? 'person_export.included_customer' : 'person_export.included_donor')}</p>
          <p>{t('person_export.excluded')}</p>
          {kind === 'customer' && <p>{t('person_export.excluded_customer')}</p>}
        </>
      ),
      okText: t('person_export.confirm_ok'),
      cancelText: t('common.cancel'),
      onOk: runExport,
    })

  return (
    <HelpTooltip text={label}>
      <Button type="text" icon={<DownloadOutlined />} aria-label={label} onClick={confirm} />
    </HelpTooltip>
  )
}
