/**
 * DonatorMobileCard
 * Builds the compact/expanded card content for a single donator, used by
 * DonatorList's `renderMobileCard` prop passed to `EntityList` on mobile
 * viewports.
 */

import { Space, Typography } from 'antd'
import { ContactRenderer, AddressRenderer } from '@shared/components/ListRenderers'
import { DonatorLogoAvatar } from '@shared/components/DonatorLogoAvatar'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import type { Donator } from '@shared/types/donator'
import { getSafeHttpUrl } from '@shared/utils'

const { Text } = Typography

/**
 * Builds the compact and expanded card content for a donator record.
 * @param record - The donator to render.
 * @returns Compact (logo, name, website) and expanded (contact, address, notes) JSX.
 */
export function renderDonatorMobileCard(record: Donator): EntityCardRenderResult {
  const websiteLabel = record.website_url?.replace(/^https?:\/\//, '')
  // Only http(s) becomes a link; anything else stays plain text (audit F-15).
  const websiteHref = getSafeHttpUrl(record.website_url)

  return {
    compact: (
      <Space align="center">
        <DonatorLogoAvatar donatorId={record.id} hasLogo={record.has_logo} />
        <div style={{ minWidth: 0 }}>
          <div>
            <Text strong>{record.name}</Text>
          </div>
          {websiteLabel && (
            <Text type="secondary" style={{ fontSize: '0.85em' }}>
              {websiteLabel}
            </Text>
          )}
        </div>
      </Space>
    ),
    expanded: (
      <Space orientation="vertical" size="small" style={{ width: '100%' }}>
        {websiteHref ? (
          <Typography.Link href={websiteHref} target="_blank" rel="noopener noreferrer">
            {websiteLabel}
          </Typography.Link>
        ) : (
          websiteLabel && <Text>{websiteLabel}</Text>
        )}
        <ContactRenderer email={record.email} phone={record.phone} />
        <AddressRenderer
          street={record.street}
          houseNumber={record.house_number}
          city={record.city}
          postalCode={record.postal_code}
        />
        {record.notes && <Text>{record.notes}</Text>}
      </Space>
    ),
  }
}
