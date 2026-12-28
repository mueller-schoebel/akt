import { Tabs } from 'antd'
import { useTranslation } from 'react-i18next'
import { useIsMobile } from '@shared/hooks'
import { ItemList, BlockList } from './components'

/**
 * ItemManagementScreen - Main item and block management interface
 * @returns Item management screen with tabs for items and blocks
 */
export function ItemManagementScreen() {
  const { t } = useTranslation('shared')
  const { isMobile } = useIsMobile()

  const tabItems = [
    {
      key: 'prizes',
      label: t('items.title'),
      children: <ItemList />,
    },
    {
      key: 'blocks',
      label: t('items.blocks_management.tab_title'),
      children: <BlockList />,
    },
  ]

  return (
    <Tabs
      defaultActiveKey="prizes"
      items={tabItems}
      style={{ padding: isMobile ? 0 : '0 24px 24px 24px' }}
    />
  )
}
