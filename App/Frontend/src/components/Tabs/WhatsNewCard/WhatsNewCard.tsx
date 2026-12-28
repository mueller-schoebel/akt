/**
 * WhatsNewCard Component
 * Shows the most recent curated "what's new" entries in plain language (AT-139).
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button, Card, Empty } from 'antd'
import { changelogEntries } from '@shared/changelog'
import { ChangelogEntryList } from './ChangelogEntryList'
import { ChangelogModal } from './ChangelogModal'

/** How many of the newest entries to show — keeps the dashboard uncluttered. */
const MAX_ENTRIES = 5

/** Props for {@link WhatsNewCard}. */
export interface WhatsNewCardProps {
  /** Override the entries shown; defaults to the curated changelog. Mainly for tests. */
  entries?: typeof changelogEntries
}

/**
 * Renders the newest curated changelog entries as a plain-language "what's new" list,
 * with a link to the full, filterable changelog when there are more.
 * @param props - Component props.
 * @param props.entries - Override the entries shown; defaults to the curated changelog.
 * @returns The what's-new card.
 */
export function WhatsNewCard({ entries = changelogEntries }: WhatsNewCardProps) {
  const { t } = useTranslation('shared')
  const [modalOpen, setModalOpen] = useState(false)
  const sorted = [...entries].sort((a, b) => b.date.localeCompare(a.date))
  const visible = sorted.slice(0, MAX_ENTRIES)

  return (
    <Card
      title={t('dashboard.whats_new.title')}
      extra={
        sorted.length > MAX_ENTRIES && (
          <Button type="link" onClick={() => setModalOpen(true)}>
            {t('dashboard.whats_new.view_all')}
          </Button>
        )
      }
    >
      {visible.length === 0 ? (
        <Empty description={t('dashboard.no_data')} />
      ) : (
        <ChangelogEntryList entries={visible} />
      )}
      <ChangelogModal entries={sorted} open={modalOpen} onClose={() => setModalOpen(false)} />
    </Card>
  )
}

export default WhatsNewCard
