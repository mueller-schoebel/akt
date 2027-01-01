/**
 * XlsxImportOverrideSelect
 * Per-organization override of the global Excel-import setting (#48), used in
 * the Super Admin organization table and its mobile card.
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { App, Select } from 'antd'
import { organizationService } from '@shared/services/organization/organizationService'
import type { Organization } from '@shared/types'
import { translateApiError } from '@shared/utils'

type OverrideOption = 'default' | 'on' | 'off'

const OVERRIDE_BY_OPTION: Record<OverrideOption, boolean | null> = {
  default: null,
  on: true,
  off: false,
}

/** Props of `XlsxImportOverrideSelect`. */
export interface XlsxImportOverrideSelectProps {
  organization: Organization
  /** Called after the override was saved, to reload the list. */
  onSaved: () => void
}

/**
 * Three-way choice instead of a `Switch`: "default" follows the global setting,
 * "on" and "off" override it. The backend enforces the result in the import routes.
 * @param props - Component props.
 * @param props.organization - The organization whose override is shown and changed.
 * @param props.onSaved - Called after the override was saved.
 * @returns The select.
 */
export function XlsxImportOverrideSelect({ organization, onSaved }: XlsxImportOverrideSelectProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [saving, setSaving] = useState(false)

  const override = organization.xlsx_import_override ?? null
  const value: OverrideOption = override === null ? 'default' : override ? 'on' : 'off'

  /**
   * Save the chosen override; on failure the select keeps showing the stored value.
   * @param option - The chosen option.
   */
  const handleChange = async (option: OverrideOption) => {
    setSaving(true)
    try {
      await organizationService.setXlsxImportOverride(organization.id, OVERRIDE_BY_OPTION[option])
      message.success(t('organizations.xlsx_import_override.saved'))
      onSaved()
    } catch (err: unknown) {
      message.error(translateApiError(err, t('organizations.xlsx_import_override.error')))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Select<OverrideOption>
      size="small"
      value={value}
      loading={saving}
      disabled={saving}
      onChange={handleChange}
      popupMatchSelectWidth={false}
      aria-label={t('organizations.xlsx_import_override.select_label', { name: organization.name })}
      options={[
        { value: 'default', label: t('organizations.xlsx_import_override.option_default') },
        { value: 'on', label: t('organizations.xlsx_import_override.option_on') },
        { value: 'off', label: t('organizations.xlsx_import_override.option_off') },
      ]}
    />
  )
}
