import { describe, it, expect, vi, afterEach } from 'vitest'
import { getFilenameFromContentDisposition, saveBlob } from './fileDownload'

describe('getFilenameFromContentDisposition', () => {
  it('reads a quoted filename', () => {
    expect(getFilenameFromContentDisposition('attachment; filename="los_2026_7.png"')).toBe('los_2026_7.png')
  })

  it('prefers and decodes an RFC 5987 filename*', () => {
    expect(getFilenameFromContentDisposition("attachment; filename*=UTF-8''tombola_2026_druckerei%20neu.xlsx")).toBe(
      'tombola_2026_druckerei neu.xlsx'
    )
  })

  it('returns null without a header or filename', () => {
    expect(getFilenameFromContentDisposition(undefined)).toBeNull()
    expect(getFilenameFromContentDisposition('inline')).toBeNull()
  })
})

describe('saveBlob', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('clicks a temporary download link and releases the object URL', () => {
    URL.createObjectURL = vi.fn(() => 'blob:file')
    URL.revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      expect(this.download).toBe('los_2026_7.svg')
      expect(this.getAttribute('href')).toBe('blob:file')
    })

    saveBlob(new Blob(['<svg/>']), 'los_2026_7.svg')

    expect(click).toHaveBeenCalledOnce()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:file')
    expect(document.querySelector('a[download]')).toBeNull()
  })
})
