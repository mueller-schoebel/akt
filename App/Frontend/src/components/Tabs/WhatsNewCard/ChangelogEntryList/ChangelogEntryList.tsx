import { useTranslation } from 'react-i18next'
import { Tag, Typography, Space } from 'antd'
import type { ChangelogEntry } from '@shared/changelog'

const { Text } = Typography

/** Props for {@link ChangelogEntryList}. */
export interface ChangelogEntryListProps {
  /** Entries to render, in display order. */
  entries: ChangelogEntry[]
}

/**
 * Renders changelog entries as a plain-language list with type badge, date, title and description.
 * @param props - Component props.
 * @param props.entries - Entries to render, in display order.
 * @returns The entry list.
 */
export function ChangelogEntryList({ entries }: ChangelogEntryListProps) {
  const { t, i18n } = useTranslation('shared')
  const lang = i18n.language.startsWith('de') ? 'de' : 'en'
  const locale = lang === 'de' ? 'de-DE' : 'en-US'

  return (
    <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
      {entries.map((entry) => (
        <div key={`${entry.date}-${entry.title[lang]}`}>
          <Space size="small" align="center">
            <Tag color={entry.type === 'feature' ? 'cyan' : 'success'}>
              {entry.type === 'feature'
                ? t('dashboard.whats_new.type_feature')
                : t('dashboard.whats_new.type_fix')}
            </Tag>
            <Text type="secondary">
              {new Date(`${entry.date}T00:00:00`).toLocaleDateString(locale)}
            </Text>
          </Space>
          <div>
            <Text strong>{entry.title[lang]}</Text>
          </div>
          <Text type="secondary">{entry.description[lang]}</Text>
        </div>
      ))}
    </Space>
  )
}

export default ChangelogEntryList
