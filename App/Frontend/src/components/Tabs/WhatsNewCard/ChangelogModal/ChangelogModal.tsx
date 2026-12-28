import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Empty, Input, Segmented, Select, Space } from 'antd'
import { ResponsiveModal } from '@components/ResponsiveModal'
import type { ChangelogEntry } from '@shared/changelog'
import { ChangelogEntryList } from '../ChangelogEntryList'

type TypeFilter = 'all' | ChangelogEntry['type']
type DateSort = 'newest' | 'oldest'

/** Props for {@link ChangelogModal}. */
export interface ChangelogModalProps {
  /** Every changelog entry, in any order. */
  entries: ChangelogEntry[]
  /** Whether the modal is visible. */
  open: boolean
  /** Called when the user closes the modal. */
  onClose: () => void
}

/**
 * Full changelog with a type filter, free-text search and date sort order.
 * @param props - Component props.
 * @param props.entries - Every changelog entry, in any order.
 * @param props.open - Whether the modal is visible.
 * @param props.onClose - Called when the user closes the modal.
 * @returns The changelog modal.
 */
export function ChangelogModal({ entries, open, onClose }: ChangelogModalProps) {
  const { t, i18n } = useTranslation('shared')
  const lang = i18n.language.startsWith('de') ? 'de' : 'en'
  const [typeFilter, setTypeFilter] = useState<TypeFilter>('all')
  const [search, setSearch] = useState('')
  const [dateSort, setDateSort] = useState<DateSort>('newest')

  const needle = search.trim().toLowerCase()
  const visible = entries
    .filter((entry) => typeFilter === 'all' || entry.type === typeFilter)
    .filter(
      (entry) =>
        !needle ||
        `${entry.title[lang]} ${entry.description[lang]}`.toLowerCase().includes(needle)
    )
    .sort((a, b) =>
      dateSort === 'newest' ? b.date.localeCompare(a.date) : a.date.localeCompare(b.date)
    )

  return (
    <ResponsiveModal
      title={t('dashboard.whats_new.all_title')}
      open={open}
      onCancel={onClose}
      footer={null}
      width={640}
      destroyOnHidden
    >
      <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
        <Space wrap>
          <Segmented<TypeFilter>
            value={typeFilter}
            onChange={setTypeFilter}
            options={[
              { value: 'all', label: t('dashboard.whats_new.filter_all') },
              { value: 'feature', label: t('dashboard.whats_new.type_feature') },
              { value: 'fix', label: t('dashboard.whats_new.type_fix') },
            ]}
          />
          <Select<DateSort>
            value={dateSort}
            onChange={setDateSort}
            aria-label={t('dashboard.whats_new.sort_label')}
            options={[
              { value: 'newest', label: t('dashboard.whats_new.sort_newest') },
              { value: 'oldest', label: t('dashboard.whats_new.sort_oldest') },
            ]}
          />
        </Space>
        <Input.Search
          allowClear
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder={t('dashboard.whats_new.search_placeholder')}
          aria-label={t('dashboard.whats_new.search_placeholder')}
        />
        {visible.length === 0 ? (
          <Empty description={t('dashboard.whats_new.no_results')} />
        ) : (
          <ChangelogEntryList entries={visible} />
        )}
      </Space>
    </ResponsiveModal>
  )
}

export default ChangelogModal
