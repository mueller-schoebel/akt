import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { useQrScanner } from './useQrScanner'

const stopTrack = vi.fn()
const fakeStream = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream

/**
 * Installs a fake `navigator.mediaDevices.getUserMedia`.
 * @param impl - The fake implementation, or `undefined` to remove `mediaDevices`.
 */
function mockGetUserMedia(impl: (() => Promise<MediaStream>) | undefined) {
  Object.defineProperty(navigator, 'mediaDevices', {
    value: impl ? { getUserMedia: vi.fn(impl) } : undefined,
    configurable: true,
  })
}

/**
 * Installs a fake native `BarcodeDetector` whose detections come from `results`, one per call.
 * @param results - Raw values to return on successive `detect()` calls (`null` = nothing found).
 * @returns The mocked `detect` function.
 */
function mockBarcodeDetector(results: Array<string | null>) {
  const detect = vi.fn(async () => {
    const next = results.length > 1 ? results.shift() : results[0]
    return next ? [{ rawValue: next }] : []
  })
  vi.stubGlobal(
    'BarcodeDetector',
    class {
      static getSupportedFormats = async () => ['qr_code']
      detect = detect
    }
  )
  return detect
}

describe('useQrScanner', () => {
  let video: HTMLVideoElement

  beforeEach(() => {
    video = document.createElement('video')
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
    stopTrack.mockClear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('stays idle and never touches the camera while disabled', () => {
    mockGetUserMedia(() => Promise.resolve(fakeStream))
    const { result } = renderHook(() => useQrScanner({ current: video }, { enabled: false, onDetect: () => true }))

    expect(result.current.status).toBe('idle')
    expect(navigator.mediaDevices.getUserMedia).not.toHaveBeenCalled()
  })

  it('reports unsupported when the browser exposes no camera API (e.g. plain HTTP)', async () => {
    mockGetUserMedia(undefined)
    const { result } = renderHook(() => useQrScanner({ current: video }, { enabled: true, onDetect: () => true }))

    await waitFor(() => expect(result.current.status).toBe('unsupported'))
  })

  it('reports denied when the camera permission is refused', async () => {
    mockGetUserMedia(() => Promise.reject(new DOMException('nope', 'NotAllowedError')))
    const { result } = renderHook(() => useQrScanner({ current: video }, { enabled: true, onDetect: () => true }))

    await waitFor(() => expect(result.current.status).toBe('denied'))
  })

  it('keeps scanning past rejected codes and stops the camera on an accepted one', async () => {
    mockGetUserMedia(() => Promise.resolve(fakeStream))
    mockBarcodeDetector([null, 'not a claim code', 'the-claim-code'])
    const onDetect = vi.fn((raw: string) => raw === 'the-claim-code')

    const { result } = renderHook(() => useQrScanner({ current: video }, { enabled: true, onDetect }))

    await waitFor(() => expect(result.current.status).toBe('detected'), { timeout: 2000 })
    expect(onDetect).toHaveBeenCalledWith('not a claim code')
    expect(onDetect).toHaveBeenLastCalledWith('the-claim-code')
    expect(stopTrack).toHaveBeenCalled()
  })

  it('releases the camera on unmount', async () => {
    mockGetUserMedia(() => Promise.resolve(fakeStream))
    mockBarcodeDetector([null])

    const { result, unmount } = renderHook(() =>
      useQrScanner({ current: video }, { enabled: true, onDetect: () => false })
    )
    await waitFor(() => expect(result.current.status).toBe('scanning'))
    unmount()

    expect(stopTrack).toHaveBeenCalled()
    expect(video.srcObject).toBeNull()
  })
})
