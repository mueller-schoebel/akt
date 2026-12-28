import type { ReactNode } from 'react'
import { App, Card, InputNumber, Switch, Typography } from 'antd'
import type { TFunction } from 'i18next'
import { useDemoFeatureToggle } from '../hooks/useDemoFeatureToggle'
import { useXlsxImportFeatureToggle } from '../hooks/useXlsxImportFeatureToggle'
import { useDemoOrgPwaDefaultToggle } from '../hooks/useDemoOrgPwaDefaultToggle'
import { useDemoOrgLifetimeSetting } from '../hooks/useDemoOrgLifetimeSetting'
import { useOrgRetentionDaysSetting } from '../hooks/useOrgRetentionDaysSetting'
import { RetentionDefaultsSetting } from '../RetentionDefaultsSetting'

const { Text } = Typography

/**
 * One settings row: label and description on the left, control on the right.
 * @param props - Row props.
 * @param props.label - Setting name.
 * @param props.description - Short explanation shown beneath the label.
 * @param props.children - The setting's control.
 * @returns The settings row.
 */
function SettingRow({
  label,
  description,
  children,
}: {
  label: string
  description: string
  children: ReactNode
}) {
  return (
    <div
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        gap: 16,
        flexWrap: 'wrap',
        padding: '8px 0',
      }}
    >
      <div>
        <Text strong style={{ display: 'block' }}>
          {label}
        </Text>
        <Text type="secondary">{description}</Text>
      </div>
      {children}
    </div>
  )
}

interface PlatformSettingsBarProps {
  /** Translation function. */
  t: TFunction
  /** Active UI locale, used to format dates in confirmation dialogs. */
  locale: string
}

/**
 * Super-Admin-only platform settings bar rendered above `OrganizationList`'s
 * table: the demo-org feature toggle (AT-152), the Excel-import feature
 * toggle, the demo-org lifetime setting (AT-215), the PWA start value of
 * new demo orgs (AT-233), and the org soft-delete
 * retention window (AT-216).
 *
 * Extracted out of `OrganizationList` (AT-215) purely to keep that
 * component under the project's 200-line-per-file convention, not because
 * it's reused elsewhere — mirrors AT-181's precedent for the same file.
 * @param props - Component props.
 * @param props.t - Translation function.
 * @param props.locale - Active UI locale, used to format dates in confirmation dialogs.
 * @returns The platform settings bar.
 */
export function PlatformSettingsBar({ t, locale }: PlatformSettingsBarProps) {
  const { message, modal } = App.useApp()
  const demoFeatureToggle = useDemoFeatureToggle({ t, message })
  const xlsxImportToggle = useXlsxImportFeatureToggle({ t, message })
  const demoOrgPwaDefaultToggle = useDemoOrgPwaDefaultToggle({ t, message })
  const demoOrgLifetimeSetting = useDemoOrgLifetimeSetting({ t, message })
  const orgRetentionDaysSetting = useOrgRetentionDaysSetting({ t, message, modal, locale })

  /**
   * Persist an input's current value if it is a positive integer, shared by the
   * `InputNumber`s' blur handlers.
   * @param rawValue - The input element's current string value.
   * @param save - Persists the validated value.
   */
  const saveIfPositiveInt = (rawValue: string, save: (value: number) => Promise<unknown>) => {
    const value = Number(rawValue)
    if (Number.isInteger(value) && value > 0) {
      void save(value)
    }
  }

  return (
    <Card
      size="small"
      title={t('organizations.platform_settings.title')}
      extra={<Text type="secondary">{t('organizations.platform_settings.description')}</Text>}
      style={{ marginBottom: 16 }}
    >
      <SettingRow
        label={t('organizations.demo_feature.toggle_label')}
        description={t('organizations.platform_settings.demo_description')}
      >
        <Switch
          checked={demoFeatureToggle.enabled}
          loading={demoFeatureToggle.loading}
          onChange={demoFeatureToggle.toggle}
          aria-label={t('organizations.demo_feature.toggle_label')}
        />
      </SettingRow>
      <SettingRow
        label={t('organizations.xlsx_import.toggle_label')}
        description={t('organizations.platform_settings.xlsx_description')}
      >
        <Switch
          checked={xlsxImportToggle.enabled}
          loading={xlsxImportToggle.loading}
          onChange={xlsxImportToggle.toggle}
          aria-label={t('organizations.xlsx_import.toggle_label')}
        />
      </SettingRow>
      <SettingRow
        label={t('organizations.demo_org_lifetime.label')}
        description={t('organizations.platform_settings.lifetime_description')}
      >
        <InputNumber
          min={1}
          precision={0}
          value={demoOrgLifetimeSetting.minutes}
          disabled={demoOrgLifetimeSetting.loading}
          onPressEnter={(e) => (e.target as HTMLInputElement).blur()}
          onBlur={(e) => saveIfPositiveInt(e.target.value, demoOrgLifetimeSetting.save)}
          aria-label={t('organizations.demo_org_lifetime.label')}
        />
      </SettingRow>
      <SettingRow
        label={t('organizations.demo_org_pwa_default.toggle_label')}
        description={t('organizations.platform_settings.demo_pwa_description')}
      >
        <Switch
          checked={demoOrgPwaDefaultToggle.enabled}
          loading={demoOrgPwaDefaultToggle.loading}
          onChange={demoOrgPwaDefaultToggle.toggle}
          aria-label={t('organizations.demo_org_pwa_default.toggle_label')}
        />
      </SettingRow>
      <SettingRow
        label={t('organizations.org_retention.label')}
        description={t('organizations.platform_settings.retention_description')}
      >
        <InputNumber
          min={1}
          precision={0}
          value={orgRetentionDaysSetting.days}
          disabled={orgRetentionDaysSetting.loading}
          onPressEnter={(e) => (e.target as HTMLInputElement).blur()}
          onBlur={(e) => saveIfPositiveInt(e.target.value, orgRetentionDaysSetting.save)}
          aria-label={t('organizations.org_retention.label')}
        />
      </SettingRow>
      <RetentionDefaultsSetting />
    </Card>
  )
}

export default PlatformSettingsBar
