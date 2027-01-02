/* eslint-disable jsdoc/require-jsdoc */
import { Switch, Tag } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { TFunction } from 'i18next'
import type { Organization } from '@shared/types'
import { formatCurrency } from '@shared/utils'
import { XlsxImportOverrideSelect } from '../../XlsxImportOverrideSelect'
import { HelpTooltip } from '@components/HelpTooltip'

/** Fallback restore window, in days — matches the backend's default before the AT-216 setting loads. */
export const DEFAULT_RESTORE_WINDOW_DAYS = 30

/**
 * Compute the date a soft-deleted organization's restore window expires.
 * @param deletedAt - ISO timestamp of the organization's `deleted_at`.
 * @param restoreWindowDays - The configured retention window, in days
 *   (Super-Admin-configurable, AT-216); defaults to 30 if not yet loaded.
 * @returns The expiry `Date`.
 */
export function getRestoreExpiry(
  deletedAt: string,
  restoreWindowDays: number = DEFAULT_RESTORE_WINDOW_DAYS
): Date {
  const deleted = new Date(deletedAt)
  return new Date(deleted.getTime() + restoreWindowDays * 24 * 60 * 60 * 1000)
}

interface UseOrganizationTableColumnsProps {
  t: TFunction
  onTogglePwaEnabled: (record: Organization, checked: boolean) => void
  togglingPwaEnabledId: string | null
  onXlsxImportSaved: () => void
}

/**
 * Table column definitions for the Super Admin organization list.
 *
 * Includes the inline `stats` fields returned by `GET /api/admin/organizations`
 * (user/item/donor/customer counts, total item value, active years) and a
 * status column showing "active" or "deleted, expires <date>".
 * @param props - Hook props.
 * @param props.t - Translation function.
 * @param props.onTogglePwaEnabled - Called with the row's Organization and the new checked value when its PWA `Switch` is toggled.
 * @param props.togglingPwaEnabledId - Id of the organization whose PWA toggle request is in flight, for that row's `Switch` loading state.
 * @param props.onXlsxImportSaved - Called after a row's Excel-import override was saved.
 * @returns Ant Design table column definitions for `Organization`.
 */
export function useOrganizationTableColumns({
  t,
  onTogglePwaEnabled,
  togglingPwaEnabledId,
  onXlsxImportSaved,
}: UseOrganizationTableColumnsProps): ColumnsType<Organization> {
  return [
    {
      title: t('organizations.columns.name'),
      dataIndex: 'name',
      key: 'name',
      sorter: (a: Organization, b: Organization) => a.name.localeCompare(b.name),
      // Client-side filter is safe here (AT-148) — OrganizationList loads
      // every organization at once (no server pagination), unlike the
      // paginated entity lists elsewhere in the app.
      filters: [
        { text: t('organizations.demo_badge'), value: true },
        { text: t('organizations.columns.regular'), value: false },
      ],
      onFilter: (value, record: Organization) => record.is_demo === value,
      render: (name: string, record: Organization) => (
        <>
          {name}
          {record.is_demo && (
            <Tag color="purple" style={{ marginInlineStart: 8 }}>
              {t('organizations.demo_badge')}
            </Tag>
          )}
        </>
      ),
    },
    {
      title: t('organizations.columns.slug'),
      dataIndex: 'slug',
      key: 'slug',
      sorter: (a: Organization, b: Organization) => a.slug.localeCompare(b.slug),
    },
    {
      title: t('organizations.columns.user_count'),
      dataIndex: ['stats', 'user_count'],
      key: 'user_count',
      sorter: (a: Organization, b: Organization) =>
        (a.stats?.user_count ?? 0) - (b.stats?.user_count ?? 0),
    },
    {
      title: t('organizations.columns.item_count'),
      dataIndex: ['stats', 'item_count'],
      key: 'item_count',
      sorter: (a: Organization, b: Organization) =>
        (a.stats?.item_count ?? 0) - (b.stats?.item_count ?? 0),
    },
    {
      title: t('organizations.columns.prize_units'),
      dataIndex: ['stats', 'prize_units'],
      key: 'prize_units',
      sorter: (a: Organization, b: Organization) =>
        (a.stats?.prize_units ?? 0) - (b.stats?.prize_units ?? 0),
    },
    {
      title: t('organizations.columns.donor_count'),
      dataIndex: ['stats', 'donor_count'],
      key: 'donor_count',
      sorter: (a: Organization, b: Organization) =>
        (a.stats?.donor_count ?? 0) - (b.stats?.donor_count ?? 0),
    },
    {
      title: t('organizations.columns.customer_count'),
      dataIndex: ['stats', 'customer_count'],
      key: 'customer_count',
      sorter: (a: Organization, b: Organization) =>
        (a.stats?.customer_count ?? 0) - (b.stats?.customer_count ?? 0),
    },
    {
      title: t('organizations.columns.total_item_value'),
      dataIndex: ['stats', 'total_item_value'],
      key: 'total_item_value',
      sorter: (a: Organization, b: Organization) =>
        (a.stats?.total_item_value ?? 0) - (b.stats?.total_item_value ?? 0),
      render: (value: number | undefined, record: Organization) =>
        formatCurrency(value, record.currency),
    },
    {
      title: t('organizations.columns.years'),
      dataIndex: ['stats', 'years'],
      key: 'years',
      sorter: (a: Organization, b: Organization) =>
        (a.stats?.years?.length ?? 0) - (b.stats?.years?.length ?? 0),
      render: (years: number[] | undefined) => (years && years.length > 0 ? years.join(', ') : '-'),
    },
    {
      title: t('organizations.columns.pwa_enabled'),
      key: 'pwa_enabled',
      sorter: (a: Organization, b: Organization) => Number(a.pwa_enabled) - Number(b.pwa_enabled),
      filters: [
        { text: t('entity_list.yes'), value: true },
        { text: t('entity_list.no'), value: false },
      ],
      onFilter: (value, record: Organization) => record.pwa_enabled === value,
      render: (_: unknown, record: Organization) => (
        <HelpTooltip helpKey="help.superadmin.customerApp">
          <Switch
            checked={record.pwa_enabled}
            loading={togglingPwaEnabledId === record.id}
            onChange={(checked) => onTogglePwaEnabled(record, checked)}
            aria-label={t('organizations.pwa_enabled.column_label')}
          />
        </HelpTooltip>
      ),
    },
    {
      title: t('organizations.columns.xlsx_import'),
      key: 'xlsx_import_override',
      render: (_: unknown, record: Organization) => (
        <XlsxImportOverrideSelect organization={record} onSaved={onXlsxImportSaved} />
      ),
    },
    {
      title: t('organizations.columns.status'),
      key: 'status',
      sorter: (a: Organization, b: Organization) =>
        Number(a.deleted_at !== null) - Number(b.deleted_at !== null),
      filters: [
        { text: t('organizations.status.active'), value: 'active' },
        { text: t('organizations.status.deleted'), value: 'deleted' },
      ],
      onFilter: (value, record: Organization) =>
        value === 'active' ? record.deleted_at === null : record.deleted_at !== null,
      render: (_: unknown, record: Organization) =>
        record.deleted_at === null ? (
          <Tag color="success">{t('organizations.status.active')}</Tag>
        ) : (
          <Tag color="default">{t('organizations.status.deleted')}</Tag>
        ),
    },
  ]
}
