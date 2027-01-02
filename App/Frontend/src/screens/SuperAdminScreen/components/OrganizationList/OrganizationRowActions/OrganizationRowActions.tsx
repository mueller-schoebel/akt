import type { TFunction } from 'i18next'
import { Button, Popconfirm, Space, Tag } from 'antd'
import { DeleteOutlined, UndoOutlined } from '@ant-design/icons'
import { HelpTooltip } from '@components/HelpTooltip'
import { DeleteConfirm } from '@components/DeleteConfirm'
import type { Organization } from '@shared/types'
import { DEFAULT_RESTORE_WINDOW_DAYS, getRestoreExpiry } from '../hooks/useOrganizationTableColumns'

/** Props of {@link OrganizationRowActions}. */
export interface OrganizationRowActionsProps {
  /** Organization of the table row. */
  record: Organization
  /** Translation function. */
  t: TFunction
  /** Active UI locale, used to format the restore expiry date. */
  locale: string
  /** Platform restore window in days (undefined while loading). */
  orgRetentionDays: number | undefined
  /** Soft-deletes the organization. */
  onSoftDelete: (id: string) => void
  /** Restores a soft-deleted organization. */
  onRestore: (id: string) => void
}

/**
 * Row actions of the super-admin organization list: soft-delete for active
 * organizations, expiry tag plus restore for soft-deleted ones. Both icon-only
 * buttons carry a help tooltip explaining the consequence (AT-299).
 * @param props - Component props.
 * @param props.record - Organization of the row.
 * @param props.t - Translation function.
 * @param props.locale - Active UI locale.
 * @param props.orgRetentionDays - Platform restore window in days.
 * @param props.onSoftDelete - Soft-delete callback.
 * @param props.onRestore - Restore callback.
 * @returns The row actions.
 */
export function OrganizationRowActions({
  record,
  t,
  locale,
  orgRetentionDays,
  onSoftDelete,
  onRestore,
}: OrganizationRowActionsProps) {
  if (record.deleted_at === null) {
    return (
      <HelpTooltip helpKey="help.superadmin.deleteOrg">
        <DeleteConfirm
          entity={t('organizations.singular')}
          name={record.name}
          consequence={
            record.is_demo
              ? t('delete_consequences.organization_demo')
              : t('delete_consequences.organization', {
                  days: orgRetentionDays ?? DEFAULT_RESTORE_WINDOW_DAYS,
                })
          }
          onConfirm={() => onSoftDelete(record.id)}
        >
          <Button
            type="text"
            danger
            icon={<DeleteOutlined aria-label={t('help.superadmin.deleteOrg')} />}
            aria-label={t('help.superadmin.deleteOrg')}
          />
        </DeleteConfirm>
      </HelpTooltip>
    )
  }
  return (
    <Space size="small">
      <Tag color="default">
        {t('organizations.status.deleted_expires', {
          date: getRestoreExpiry(record.deleted_at, orgRetentionDays).toLocaleDateString(locale),
        })}
      </Tag>
      <HelpTooltip helpKey="help.superadmin.restoreOrg">
        <Popconfirm
          title={t('organizations.restore_confirm_title')}
          description={t('organizations.restore_confirm_desc')}
          onConfirm={() => onRestore(record.id)}
          okText={t('entity_list.yes')}
          cancelText={t('entity_list.no')}
        >
          <Button
            type="text"
            icon={<UndoOutlined aria-label={t('help.superadmin.restoreOrg')} />}
            aria-label={t('help.superadmin.restoreOrg')}
          />
        </Popconfirm>
      </HelpTooltip>
    </Space>
  )
}

export default OrganizationRowActions
