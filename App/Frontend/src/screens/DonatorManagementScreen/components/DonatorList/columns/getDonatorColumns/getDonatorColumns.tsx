import { Space, Typography } from 'antd'
import { UserOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/lib/table'
import type { TFunction } from 'i18next'
import { DonatorLogoAvatar } from '@shared/components/DonatorLogoAvatar'
import type { Donator } from '@shared/types/donator'
import { getSafeHttpUrl } from '@shared/utils'

const { Text } = Typography

/**
 * Builds the donator table columns (logo, name, contact, website, address, notes).
 * @param t - Translation function for column titles.
 * @returns Column definitions for the donator EntityList.
 */
export function getDonatorColumns(t: TFunction): ColumnsType<Donator> {
  return [
    {
      title: '',
      key: 'logo',
      width: 48,
      /**
       * Renders the donator's logo thumbnail, or a placeholder icon when none is set.
       * @param _ - Unused (read from record).
       * @param record - The donator record containing id and has_logo.
       * @returns A small logo avatar.
       */
      render: (_, record) => <DonatorLogoAvatar donatorId={record.id} hasLogo={record.has_logo} />,
    },
    {
      title: t('common.name'),
      key: 'name',
      width: 300,
      /**
       * Renders donator name with user icon
       * @param _ - The name value (unused, read from record)
       * @param record - The donator record containing name
       * @returns Styled name display with icon
       */
      render: (_, record) => (
        <Space>
          <UserOutlined />
          <Text strong>{record.name}</Text>
        </Space>
      ),
      // Sorted server-side (AT-148) — matches DONATOR_SORTABLE_FIELDS['name'] on the backend.
      sorter: true,
    },
    {
      title: t('common.contact'),
      key: 'email',
      width: 200,
      /**
       * Renders contact information (email and phone)
       * @param _ - The contact value (unused, read from record)
       * @param record - The donator record containing contact info
       * @returns Contact information display or dash
       */
      render: (_, record) => (
        <div>
          {record.email && <div>{record.email}</div>}
          {record.phone && <div>{record.phone}</div>}
          {!record.email && !record.phone && <Text type="secondary">-</Text>}
        </div>
      ),
      // Sorted server-side (AT-148 follow-up) by email — matches
      // DONATOR_SORTABLE_FIELDS['email'] on the backend.
      sorter: true,
    },
    {
      title: t('common.website'),
      key: 'website_url',
      width: 180,
      ellipsis: true,
      /**
       * Renders the donator's website as an external link (http/https only,
       * anything else as plain text, audit F-15), or a dash if empty.
       * @param _ - The website value (unused, read from record)
       * @param record - The donator record containing website_url
       * @returns A safe external link, plain text or a dash
       */
      render: (_, record) => {
        if (!record.website_url) return <Text type="secondary">-</Text>
        const href = getSafeHttpUrl(record.website_url)
        const label = record.website_url.replace(/^https?:\/\//, '')
        return href ? (
          <Typography.Link href={href} target="_blank" rel="noopener noreferrer">
            {label}
          </Typography.Link>
        ) : (
          <Text>{label}</Text>
        )
      },
      // Not server-sortable — `website_url` isn't in DONATOR_SORTABLE_FIELDS on the backend.
    },
    {
      title: t('common.address'),
      key: 'city',
      width: 220,
      /**
       * Renders complete address from donator record
       * @param _ - The address value (unused, read from record)
       * @param record - The donator record containing address fields
       * @returns Formatted address display or dash if not available
       */
      render: (_, record) => {
        const hasAddress = record.street || record.house_number || record.city || record.postal_code
        if (!hasAddress) return <Text type="secondary">-</Text>

        return (
          <div>
            {(record.street || record.house_number) && (
              <div>{[record.street, record.house_number].filter(Boolean).join(' ')}</div>
            )}
            {(record.postal_code || record.city) && (
              <Text type="secondary">
                {[record.postal_code, record.city].filter(Boolean).join(' ')}
              </Text>
            )}
          </div>
        )
      },
      // Sorted server-side (AT-148 follow-up) by city — matches
      // DONATOR_SORTABLE_FIELDS['city'] on the backend.
      sorter: true,
    },
    {
      title: t('common.notes'),
      key: 'notes',
      width: 240,
      ellipsis: true,
      /**
       * Renders the donator's notes, truncated with a tooltip, or a dash if empty.
       * @param _ - The notes value (unused, read from record)
       * @param record - The donator record containing notes
       * @returns Truncated notes text with full text on hover, or a dash
       */
      render: (_, record) =>
        record.notes ? (
          <Text ellipsis={{ tooltip: record.notes }}>{record.notes}</Text>
        ) : (
          <Text type="secondary">-</Text>
        ),
      // Not server-sortable — `notes` isn't in DONATOR_SORTABLE_FIELDS on the backend.
    },
  ]
}
