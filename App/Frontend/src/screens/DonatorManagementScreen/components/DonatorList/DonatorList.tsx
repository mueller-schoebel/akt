/**
 * DonatorList Component
 * Displays a list of donators with search and CRUD operations
 * Uses the generic EntityList component for consistent UI/UX
 */

import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button, Space } from 'antd'
import { UploadOutlined } from '@ant-design/icons'
import donatorService from '@shared/services/donator/donatorService'
import { usePermission } from '@shared/hooks'
import donatorImportService from '@shared/services/donatorImport/donatorImportService'
import type { Donator } from '@shared/types/donator'
import { getDonatorColumns } from './columns/getDonatorColumns'
import { DonatorForm } from '../DonatorForm'
import { ImportDonatorsModal } from '../ImportDonatorsModal'
import EntityList from '@components/EntityList/EntityList'
import { PersonExportAction } from '@components/PersonExportAction'
import { renderDonatorMobileCard } from './components'

/**
 * DonatorList Component - Displays list of donators with search and CRUD operations
 * Uses the generic EntityList component for consistent UI/UX
 * @returns Donator list component with search, pagination, and operations
 */
export function DonatorList() {
  const { t } = useTranslation('shared')

  const [importEnabled, setImportEnabled] = useState(false)
  const [importModalOpen, setImportModalOpen] = useState(false)
  const [listKey, setListKey] = useState(0)
  // AT-353: read-only donors users see the list without import/create/edit/delete.
  const canWrite = usePermission('donors', 'write')

  useEffect(() => {
    let cancelled = false
    // Reads the org-readable GET /api/donators/import/status, NOT the
    // Super-Admin-only appSettingService.getXlsxImportEnabled() — that one
    // 403s for every org-admin JWT, which would keep this button hidden
    // forever thanks to the fail-closed catch below.
    donatorImportService
      .getXlsxImportEnabled()
      .then((enabled) => {
        if (!cancelled) setImportEnabled(enabled)
      })
      .catch(() => {
        // Fails closed — if the flag can't be loaded, the button stays hidden.
      })
    return () => {
      cancelled = true
    }
  }, [])

  const columns = getDonatorColumns(t)

  return (
    <>
      {canWrite && importEnabled && (
        <Space style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 16 }}>
          <Button icon={<UploadOutlined />} onClick={() => setImportModalOpen(true)}>
            {t('donators.import.button_label')}
          </Button>
        </Space>
      )}
      <ImportDonatorsModal
        open={importModalOpen}
        onCancel={() => setImportModalOpen(false)}
        onImported={() => {
          setImportModalOpen(false)
          setListKey((k) => k + 1)
        }}
      />
      <EntityList<Donator>
        key={listKey}
        title={t('donators.title')}
        entityNameSingular={t('donators.entity_name_singular')}
        entityNamePlural={t('donators.entity_name_plural')}
        description={t('donators.description')}
        service={{
          getAll: donatorService.getAllDonators,
          delete: donatorService.deleteDonator,
        }}
        entitiesKey="donators"
        describeDelete={(donator) => ({
          name: donator.name,
          consequence: t('delete_consequences.donator'),
        })}
        columns={columns}
        searchPlaceholder={t('donators.search_placeholder')}
        FormComponent={DonatorForm}
        formEntityPropName="donator"
        modalWidth={600}
        hideCreateButton={!canWrite}
        hideEditAction={!canWrite}
        hideDeleteAction={!canWrite}
        additionalActions={(record) => <PersonExportAction kind="donor" personId={record.id} />}
        renderMobileCard={renderDonatorMobileCard}
      />
    </>
  )
}
