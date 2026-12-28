import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { DonatorLogoAvatar } from './DonatorLogoAvatar'
import donatorService from '@shared/services/donator/donatorService'

vi.mock('@shared/services/donator/donatorService', () => ({
  default: { getDonatorLogoBlob: vi.fn() },
}))

describe('DonatorLogoAvatar', () => {
  it('shows a placeholder icon when hasLogo is false', () => {
    render(<DonatorLogoAvatar donatorId={1} hasLogo={false} />)
    expect(donatorService.getDonatorLogoBlob).not.toHaveBeenCalled()
    expect(screen.getByLabelText('shop')).toBeInTheDocument()
  })

  it('renders the fetched logo image when hasLogo is true', async () => {
    const blob = new Blob(['x'], { type: 'image/png' })
    vi.mocked(donatorService.getDonatorLogoBlob).mockResolvedValue(blob)
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:fake-url')

    render(<DonatorLogoAvatar donatorId={1} hasLogo={true} />)

    await waitFor(() => {
      expect(screen.getByRole('img')).toHaveAttribute('src', 'blob:fake-url')
    })
  })
})
