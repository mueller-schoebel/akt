import { describe, it, expect, vi, afterEach } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { useDonatorLogo } from './useDonatorLogo'
import donatorService from '@shared/services/donator/donatorService'

vi.mock('@shared/services/donator/donatorService', () => ({
  default: { getDonatorLogoBlob: vi.fn() },
}))

describe('useDonatorLogo', () => {
  afterEach(() => {
    vi.clearAllMocks()
  })

  it('returns null and does not fetch when hasLogo is false', () => {
    const { result } = renderHook(() => useDonatorLogo(1, false))
    expect(result.current.logoUrl).toBeNull()
    expect(result.current.isLoading).toBe(false)
    expect(donatorService.getDonatorLogoBlob).not.toHaveBeenCalled()
  })

  it('fetches the logo blob and exposes an object URL when hasLogo is true', async () => {
    const blob = new Blob(['fake-image'], { type: 'image/png' })
    vi.mocked(donatorService.getDonatorLogoBlob).mockResolvedValue(blob)
    const createObjectURLSpy = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:fake-url')

    const { result } = renderHook(() => useDonatorLogo(1, true))

    await waitFor(() => expect(result.current.logoUrl).toBe('blob:fake-url'))
    expect(donatorService.getDonatorLogoBlob).toHaveBeenCalledWith(1)
    createObjectURLSpy.mockRestore()
  })

  it('fails open to null on a fetch error', async () => {
    vi.mocked(donatorService.getDonatorLogoBlob).mockRejectedValue(new Error('404'))
    const { result } = renderHook(() => useDonatorLogo(1, true))
    await waitFor(() => expect(result.current.isLoading).toBe(false))
    expect(result.current.logoUrl).toBeNull()
  })

  it('re-fetches when only refreshKey changes, even though donatorId/hasLogo stay the same', async () => {
    const firstBlob = new Blob(['first'], { type: 'image/png' })
    const secondBlob = new Blob(['second'], { type: 'image/png' })
    vi.mocked(donatorService.getDonatorLogoBlob).mockResolvedValueOnce(firstBlob)
    const createObjectURLSpy = vi
      .spyOn(URL, 'createObjectURL')
      .mockReturnValueOnce('blob:first-url')
      .mockReturnValueOnce('blob:second-url')

    const { result, rerender } = renderHook(
      ({ refreshKey }: { refreshKey: number }) => useDonatorLogo(1, true, refreshKey),
      { initialProps: { refreshKey: 0 } }
    )

    await waitFor(() => expect(result.current.logoUrl).toBe('blob:first-url'))
    expect(donatorService.getDonatorLogoBlob).toHaveBeenCalledTimes(1)

    vi.mocked(donatorService.getDonatorLogoBlob).mockResolvedValueOnce(secondBlob)
    rerender({ refreshKey: 1 })

    await waitFor(() => expect(result.current.logoUrl).toBe('blob:second-url'))
    expect(donatorService.getDonatorLogoBlob).toHaveBeenCalledTimes(2)
    createObjectURLSpy.mockRestore()
  })
})
