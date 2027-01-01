/* eslint-disable jsdoc/require-jsdoc */
import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { App } from 'antd'
import { BankOutlined } from '@ant-design/icons'
import EntityList from '@components/EntityList/EntityList'
import { appSettingService } from '@shared/services/organization/appSettingService'
import { organizationService } from '@shared/services/organization/organizationService'
import type { Organization } from '@shared/types'
import { translateApiError } from '@shared/utils'
import { CreateOrganizationModal } from '../CreateOrganizationModal'
import { useOrganizationTableColumns } from './hooks/useOrganizationTableColumns'
import { PlatformSettingsBar } from './PlatformSettingsBar'
import { renderOrganizationMobileCard } from './OrganizationMobileCard'
import { OrganizationRowActions } from './OrganizationRowActions'

/**
 * Super Admin screen listing all organizations (tenants), with inline stats
 * and create/soft-delete/restore lifecycle actions.
 *
 * Mirrors `UserManagementScreen`'s pattern: an `entityService` adapter around
 * `organizationService` feeding a shared `<EntityList />`, plus a controlled
 * create modal. The list endpoint returns a bare array (no pagination), so
 * the adapter synthesizes a single-page `EntityListResponse` shape.
 *
 * Also renders `PlatformSettingsBar` above the list — the demo-org feature
 * toggle (AT-152), Excel-import toggle, demo-org lifetime setting (AT-215),
 * and org soft-delete retention window (AT-216), all backed by
 * `appSettingService`. The retention window is also loaded here directly to
 * compute each deleted row's "expires <date>" tag.
 * @returns The organization list screen.
 */
export function OrganizationList() {
  const { t, i18n } = useTranslation('shared')
  const { message } = App.useApp()

  const [listKey, setListKey] = useState(0)
  const [createModalVisible, setCreateModalVisible] = useState(false)
  const [togglingPwaEnabledId, setTogglingPwaEnabledId] = useState<string | null>(null)
  // Loaded once for display only (the "expires <date>" tag) — the actual
  // restore-window enforcement happens server-side in restore_organization.
  const [orgRetentionDays, setOrgRetentionDays] = useState<number | undefined>(undefined)

  useEffect(() => {
    let cancelled = false
    appSettingService
      .getOrgRetentionDays()
      .then((days) => !cancelled && setOrgRetentionDays(days))
      .catch(() => undefined) // Silent: getRestoreExpiry falls back to the 30-day default.
    return () => {
      cancelled = true
    }
  }, [])

  const reload = () => setListKey((prev) => prev + 1)

  // Adapter service for EntityList — the backend returns a bare array (no
  // pagination envelope), so this synthesizes the single-page shape
  // EntityList expects.
  const entityService = useMemo(
    () => ({
      getAll: async () => {
        const organizations = await organizationService.getAll()
        return {
          total: organizations.length,
          page: 1,
          per_page: organizations.length || 1,
          total_pages: 1,
          organizations,
        }
      },
      delete: async (id: string) => {
        await organizationService.softDelete(id)
      },
    }),
    []
  )

  const handleSoftDelete = async (id: string) => {
    try {
      await organizationService.softDelete(id)
      message.success(t('organizations.messages.delete_success'))
      reload()
    } catch (err: unknown) {
      message.error(translateApiError(err, t('organizations.messages.delete_error')))
    }
  }

  const handleTogglePwaEnabled = async (record: Organization, checked: boolean) => {
    setTogglingPwaEnabledId(record.id)
    try {
      await organizationService.setPwaEnabled(record.id, checked)
      message.success(
        checked
          ? t('organizations.pwa_enabled.enabled_success')
          : t('organizations.pwa_enabled.disabled_success')
      )
      reload()
    } catch (err: unknown) {
      message.error(translateApiError(err, t('organizations.pwa_enabled.toggle_error')))
    } finally {
      setTogglingPwaEnabledId(null)
    }
  }

  const handleRestore = async (id: string) => {
    try {
      await organizationService.restore(id)
      message.success(t('organizations.messages.restore_success'))
      reload()
    } catch (err: unknown) {
      message.error(translateApiError(err, t('organizations.messages.restore_error')))
    }
  }

  const columns = useOrganizationTableColumns({
    t,
    onTogglePwaEnabled: handleTogglePwaEnabled,
    togglingPwaEnabledId,
    onXlsxImportSaved: reload,
  })

  return (
    <>
      <PlatformSettingsBar t={t} locale={i18n.language} />

      <EntityList<Organization>
        key={listKey}
        title={t('organizations.title')}
        entityNameSingular={t('organizations.singular')}
        entityNamePlural={t('organizations.plural')}
        icon={<BankOutlined />}
        service={entityService}
        entitiesKey="organizations"
        columns={columns}
        searchPlaceholder={t('organizations.search_placeholder')}
        onCreateClick={() => setCreateModalVisible(true)}
        renderMobileCard={(record) =>
          renderOrganizationMobileCard(record, {
            t,
            onTogglePwaEnabled: handleTogglePwaEnabled,
            togglingPwaEnabledId,
            onXlsxImportSaved: reload,
          })
        }
        hideEditAction
        hideDeleteAction
        additionalActions={(record: Organization) => (
          <OrganizationRowActions
            record={record}
            t={t}
            locale={i18n.language}
            orgRetentionDays={orgRetentionDays}
            onSoftDelete={handleSoftDelete}
            onRestore={handleRestore}
          />
        )}
      />

      <CreateOrganizationModal
        open={createModalVisible}
        onCancel={() => setCreateModalVisible(false)}
        onSuccess={() => {
          // Close the create form (the temp-password reveal is tracked in
          // CreateOrganizationModal's own state, independent of this `open`
          // prop, so it stays visible after the form itself closes).
          setCreateModalVisible(false)
          reload()
        }}
      />
    </>
  )
}

export default OrganizationList
