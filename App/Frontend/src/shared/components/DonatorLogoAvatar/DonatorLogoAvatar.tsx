/**
 * DonatorLogoAvatar Component
 * Small logo thumbnail for a donator, or a placeholder icon when it has none.
 */

import { Avatar } from 'antd'
import { ShopOutlined } from '@ant-design/icons'
import { useDonatorLogo } from '@shared/hooks'

interface DonatorLogoAvatarProps {
  donatorId: number
  hasLogo: boolean
  size?: number
}

/**
 * DonatorLogoAvatar Component - shows a donator's logo, or a placeholder icon.
 * @param props - Component props.
 * @param props.donatorId - The donator's ID.
 * @param props.hasLogo - Whether the donator currently has a logo.
 * @param props.size - Avatar size in pixels (defaults to 32).
 * @returns A small logo avatar.
 */
export function DonatorLogoAvatar({ donatorId, hasLogo, size = 32 }: DonatorLogoAvatarProps) {
  const { logoUrl } = useDonatorLogo(donatorId, hasLogo)
  return <Avatar shape="square" size={size} src={logoUrl} icon={<ShopOutlined />} />
}
