import { Button, Divider } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from '../../BlockAssignmentTable.styles'

/**
 * Entry below the block list of a row that opens the block creation.
 * @param props - Component props.
 * @param props.onClick - Opens the block creation.
 * @returns The divider and the button.
 */
export function NewBlockOption({ onClick }: { onClick: () => void }) {
  const { t } = useTranslation('shared')
  return (
    <>
      <Divider style={styles.divider} />
      <Button
        type="text"
        icon={<PlusOutlined />}
        block
        onClick={onClick}
        style={styles.createBlockButton}
      >
        {t('items.block_table.new_block_option')}
      </Button>
    </>
  )
}
