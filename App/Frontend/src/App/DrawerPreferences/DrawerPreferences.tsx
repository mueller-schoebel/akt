import { Button, Segmented, Space } from 'antd'
import { BulbFilled, BulbOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useAppContext } from '@shared/context'
import { useLanguage } from '@shared/hooks'

/**
 * Language switcher and theme toggle shown inside the mobile navigation drawer.
 * @returns A compact preferences row.
 */
export function DrawerPreferences() {
  const { t } = useTranslation('shared')
  const { state, actions } = useAppContext()
  const { language, changeLanguage, supportedLanguages } = useLanguage()
  const isLight = state.theme === 'light'

  return (
    <Space style={{ padding: '8px 16px', justifyContent: 'space-between', width: '100%' }}>
      <Segmented
        size="small"
        aria-label={t('navigation.language')}
        value={language.split('-')[0]}
        options={Object.entries(supportedLanguages).map(([value, label]) => ({ value, label }))}
        onChange={(value) => changeLanguage(value as keyof typeof supportedLanguages)}
      />
      <Button
        type="text"
        icon={isLight ? <BulbOutlined /> : <BulbFilled />}
        onClick={() => actions.setTheme(isLight ? 'dark' : 'light')}
        title={
          isLight ? t('navigation.theme_toggle_to_dark') : t('navigation.theme_toggle_to_light')
        }
      />
    </Space>
  )
}

export default DrawerPreferences
