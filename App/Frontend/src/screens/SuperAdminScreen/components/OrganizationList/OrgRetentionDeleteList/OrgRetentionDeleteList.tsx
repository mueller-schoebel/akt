import { List, Typography } from 'antd'
import type { TFunction } from 'i18next'
import type { OrgRetentionPreviewOrg } from '@shared/services/organization/appSettingService'

const { Text } = Typography

/** Props for {@link OrgRetentionDeleteList}. */
export interface OrgRetentionDeleteListProps {
  /** Organizations a candidate retention window would delete immediately. */
  organizations: OrgRetentionPreviewOrg[]
  /** Translation function. */
  t: TFunction
  /** Locale used to format the deletion dates. */
  locale: string
}

/**
 * Confirmation body for lowering the org retention window: the warning text plus
 * every organization that would be permanently deleted right away.
 * @param props - Component props.
 * @param props.organizations - Organizations that would be deleted.
 * @param props.t - Translation function.
 * @param props.locale - Locale for date formatting.
 * @returns The dialog content.
 */
export function OrgRetentionDeleteList({ organizations, t, locale }: OrgRetentionDeleteListProps) {
  return (
    <div>
      <p>{t('organizations.org_retention.confirm_body')}</p>
      <List
        size="small"
        bordered
        dataSource={organizations}
        renderItem={(org) => (
          <List.Item>
            <List.Item.Meta
              title={<Text strong>{org.name}</Text>}
              description={`${org.slug}${
                org.deleted_at
                  ? ` · ${t('organizations.org_retention.deleted_on', {
                      date: new Date(org.deleted_at).toLocaleDateString(locale),
                    })}`
                  : ''
              }`}
            />
          </List.Item>
        )}
      />
    </div>
  )
}

export default OrgRetentionDeleteList
