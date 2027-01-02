import { Dropdown, type MenuProps } from 'antd'

/** Props of {@link ThemeMenu}. */
export interface ThemeMenuProps {
  items: MenuProps['items']
  selectedKey: string
  open: boolean
  onOpenChange: (open: boolean) => void
  onSelect: (key: string) => void
  children: React.ReactNode
}

/**
 * The dropdown of the theme toggle. In its own module so that the login page loads Ant
 * Design's menu only when the menu is used (#64).
 * @param props - Component props.
 * @param props.items - Menu entries.
 * @param props.selectedKey - Key of the current mode.
 * @param props.open - Whether the menu is shown.
 * @param props.onOpenChange - Called when the menu opens or closes.
 * @param props.onSelect - Called with the chosen key.
 * @param props.children - The button that opens the menu.
 * @returns The dropdown around the button.
 */
export function ThemeMenu({
  items,
  selectedKey,
  open,
  onOpenChange,
  onSelect,
  children,
}: ThemeMenuProps) {
  return (
    <Dropdown
      trigger={['click']}
      open={open}
      onOpenChange={onOpenChange}
      menu={{
        items,
        selectable: true,
        selectedKeys: [selectedKey],
        /**
         * Reports the chosen entry.
         * @param info - Ant Design menu click info.
         * @param info.key - Selected menu key.
         * @returns Nothing.
         */
        onClick: ({ key }) => onSelect(key),
      }}
    >
      {children}
    </Dropdown>
  )
}
